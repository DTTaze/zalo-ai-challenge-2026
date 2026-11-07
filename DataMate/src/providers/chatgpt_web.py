"""ChatGPT Web UI adapter backed by a persistent, visible Playwright browser."""

from __future__ import annotations

import asyncio
import contextvars
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from playwright.async_api import BrowserContext, Page, TimeoutError as PlaywrightTimeoutError, async_playwright

logger = logging.getLogger("datamate.chatgpt_web")


class ChatGPTWebUnavailableError(RuntimeError):
    """The web UI cannot accept prompts in the current browser session."""


class ChatGPTWebBlockedError(ChatGPTWebUnavailableError):
    """ChatGPT has explicitly restricted the current session or traffic pattern."""


@dataclass
class _WorkerSession:
    page: Page
    conversation_started: bool = False


class ChatGPTWebClient:
    """Send agent turns through a signed-in ChatGPT web session (no API key)."""

    def __init__(
        self,
        *,
        profile_dir: Path,
        browser_channel: str = "chrome",
        chatgpt_url: str = "https://chatgpt.com/",
        response_timeout_sec: float = 300.0,
        guest_mode: bool = False,
    ) -> None:
        self.profile_dir = profile_dir
        if browser_channel not in {"chrome", "msedge"}:
            raise ValueError("DATAMATE_BROWSER_CHANNEL must be 'chrome' or 'msedge'.")
        self.browser_channel = browser_channel
        self.chatgpt_url = chatgpt_url
        self.response_timeout_ms = int(response_timeout_sec * 1000)
        self.guest_mode = guest_mode
        self._playwright: Any = None
        self._context: BrowserContext | None = None
        self._session: contextvars.ContextVar[_WorkerSession | None] = contextvars.ContextVar(
            "datamate_chatgpt_web_worker_session", default=None
        )
        self._init_lock = asyncio.Lock()
        self._conversation_start_lock = asyncio.Lock()
        self._clipboard_lock = asyncio.Lock()
        self._pages: list[Page] = []

    async def health_check(self) -> None:
        """Verify page readiness without sending a repetitive probe message.

        The first real dataset question acts as the canary. This check only confirms that
        Temporary Chat and High reasoning are available, avoiding an extra conversation
        on every watchdog restart.
        """
        for attempt in range(2):
            page: Page | None = None
            try:
                context = await self._ensure_context()
                page = await context.new_page()
                await page.goto(self.chatgpt_url, wait_until="domcontentloaded")
                await self._dismiss_cookie_banner(page)
                await self._wait_for_prompt(page, timeout_sec=20)
                if not self.guest_mode:
                    await self._enable_temporary_chat(page)
                    await self._set_reasoning_high(page)
                await self._raise_if_blocked(page)
                logger.info("ChatGPT Web readiness check passed without sending a message.")
                return
            except ChatGPTWebBlockedError:
                raise
            except Exception as exc:
                if page is not None and "browser verification page" in str(exc).lower():
                    raise ChatGPTWebUnavailableError(
                        "ChatGPT Web is showing a browser verification page; complete it in Chromium and retry."
                    ) from exc
                if attempt == 1:
                    raise ChatGPTWebUnavailableError(
                        f"ChatGPT Web health check failed after Chromium restart: {exc}"
                    ) from exc
                logger.warning("ChatGPT Web health check failed; restarting Chromium once: %s", exc)
                await self._restart_context()
            finally:
                if page is not None and not page.is_closed():
                    await page.close()

    async def start_conversation(self) -> None:
        """Open a fresh chat in this worker's dedicated tab."""
        async with self._conversation_start_lock:
            session = self._session.get()
            if session is None or session.page.is_closed():
                context = await self._ensure_context()
                page = await context.new_page()
                self._pages.append(page)
                session = _WorkerSession(page=page)
                self._session.set(session)
            page = session.page
            await page.goto(self.chatgpt_url, wait_until="domcontentloaded")
            await self._dismiss_cookie_banner(page)
            await self._wait_for_prompt(page, timeout_sec=30)
            if not self.guest_mode:
                await self._enable_temporary_chat(page)
                await self._set_reasoning_high(page)
            session.conversation_started = False

    async def _dismiss_cookie_banner(self, page: Page) -> None:
        reject = page.get_by_role(
            "button",
            name=re.compile(r"^(Reject non-essential|Từ chối cookie không thiết yếu)$", re.IGNORECASE),
        )
        try:
            await reject.wait_for(state="visible", timeout=3_000)
        except PlaywrightTimeoutError:
            return
        await reject.first.evaluate("element => element.click()")
        try:
            await reject.wait_for(state="hidden", timeout=5_000)
        except PlaywrightTimeoutError:
            logger.warning("Cookie banner remained visible after rejecting non-essential cookies.")

    async def _enable_temporary_chat(self, page: Page) -> None:
        if "temporary-chat=true" in page.url:
            return
        temporary_off = page.get_by_role(
            "button", name=re.compile(r"^(Temporary chat|Trò chuyện tạm thời)$", re.IGNORECASE)
        )
        for attempt in range(3):
            if "temporary-chat=true" in page.url:
                return
            if not await temporary_off.count():
                raise ChatGPTWebUnavailableError("Temporary Chat control is missing; no prompt was sent.")
            try:
                await temporary_off.first.evaluate("element => element.click()", timeout=5_000)
                await page.wait_for_url(re.compile(r"[?&]temporary-chat=true(?:&|$)"), timeout=8_000)
                return
            except PlaywrightTimeoutError:
                if attempt < 2:
                    await asyncio.sleep(0.5)
        raise ChatGPTWebUnavailableError("Temporary chat did not activate; no prompt was sent.")

    async def _set_reasoning_high(self, page: Page) -> None:
        """Select the highest reasoning effort exposed by the ChatGPT composer."""
        model_button = page.locator(
            'button[aria-label="Select ChatGPT model"], button[aria-label="Chọn mô hình ChatGPT"]'
        ).last
        if await model_button.count():
            model_text = (await model_button.inner_text()).strip()
            if re.search(r"\b(?:high|cao)\b", model_text, re.IGNORECASE):
                logger.info("ChatGPT reasoning effort confirmed: High.")
                return

        sliders = page.locator('[role="slider"]')
        for index in range(await sliders.count()):
            slider = sliders.nth(index)
            label = " ".join(
                filter(
                    None,
                    [
                        await slider.get_attribute("aria-label"),
                        await slider.get_attribute("aria-valuetext"),
                        await slider.get_attribute("data-testid"),
                    ],
                )
            ).lower()
            if "effort" in label or "instant" in label or "thinking" in label:
                await slider.press("End")
                await asyncio.sleep(0.4)
                value_text = (await slider.get_attribute("aria-valuetext") or "").strip()
                value_now = (await slider.get_attribute("aria-valuenow") or "").strip()
                value_max = (await slider.get_attribute("aria-valuemax") or "").strip()
                value = " ".join(
                    filter(
                        None,
                        [
                            value_text,
                            await slider.get_attribute("aria-label"),
                            value_now,
                        ],
                    )
                )
                is_high = bool(re.search(r"high|extended|max", value_text, re.IGNORECASE))
                is_high = is_high or bool(value_now and value_max and value_now == value_max)
                if not is_high:
                    raise ChatGPTWebUnavailableError(
                        f"Reasoning effort did not reach High (value={value!r}, max={value_max!r})."
                    )
                logger.info("ChatGPT reasoning effort set to highest UI value: %s", value or "End")
                return

        effort_button = page.get_by_role(
            "button", name=re.compile(r"thinking effort|reasoning effort|instant|standard|high", re.IGNORECASE)
        )
        if await effort_button.count():
            await effort_button.last.click(timeout=5_000)
            high_option = page.get_by_role(
                "option", name=re.compile(r"high|extended|max", re.IGNORECASE)
            ).or_(page.get_by_role("menuitem", name=re.compile(r"high|extended|max", re.IGNORECASE)))
            if await high_option.count():
                await high_option.last.click(timeout=5_000)
                logger.info("ChatGPT reasoning effort set to High.")
                return

        raise ChatGPTWebUnavailableError(
            "Could not confirm ChatGPT reasoning effort High; no dataset prompt was sent."
        )

    async def chat_completion(
        self,
        messages: list[dict[str, Any]],
        **_: Any,
    ) -> dict[str, Any]:
        """Submit the initial instructions or the newest agent observation and await a reply."""
        session = self._session.get()
        if session is None:
            raise ChatGPTWebUnavailableError("start_conversation() must run before chat_completion().")
        if not messages:
            raise ValueError("ChatGPT Web received an empty message history.")

        if not session.conversation_started:
            system = next((str(m.get("content") or "") for m in messages if m.get("role") == "system"), "")
            user = next((str(m.get("content") or "") for m in messages if m.get("role") == "user"), "")
            prompt = (
                "Làm theo hướng dẫn hệ thống dưới đây như chỉ dẫn chính cho tác vụ DataMate. "
                "Trong các lượt sau, tôi sẽ gửi kết quả chạy sandbox và yêu cầu tiếp theo.\n\n"
                f"<system_instructions>\n{system}\n</system_instructions>\n\n"
                f"<user_request>\n{user}\n</user_request>"
            )
        else:
            latest_user = next((m for m in reversed(messages) if m.get("role") == "user"), None)
            if latest_user is None:
                raise ValueError("ChatGPT Web expected a new user observation for this turn.")
            prompt = str(latest_user.get("content") or "")

        answer = await self._send_and_read(session.page, prompt)
        session.conversation_started = True
        return {"content": answer, "usage": None, "backend": "chatgpt_web"}

    async def _ensure_context(self) -> BrowserContext:
        async with self._init_lock:
            if self._context is None:
                self.profile_dir.mkdir(parents=True, exist_ok=True)
                self._playwright = await async_playwright().start()
                self._context = await self._playwright.chromium.launch_persistent_context(
                    user_data_dir=str(self.profile_dir),
                    channel=self.browser_channel,
                    headless=False,
                    viewport={"width": 1440, "height": 1000},
                )
                await self._context.grant_permissions(
                    ["clipboard-read", "clipboard-write"], origin="https://chatgpt.com"
                )
                logger.info("ChatGPT Web opened (%s mode).", "guest" if self.guest_mode else "Plus")
            return self._context

    async def _send_and_read(self, page: Page, prompt: str, *, timeout_ms: int | None = None) -> str:
        timeout_ms = timeout_ms or self.response_timeout_ms
        if self.guest_mode:
            timeout_ms = min(timeout_ms, 90_000)
        prompt_box = self._prompt_box(page)
        await self._wait_for_prompt(page, timeout_sec=20)
        assistant_messages = self._assistant_messages(page)
        previous_count = await assistant_messages.count()
        await prompt_box.fill(prompt)

        send_button = page.get_by_role("button", name=re.compile(r"send prompt|send", re.IGNORECASE))
        if await send_button.count() and await send_button.last.is_enabled():
            await send_button.last.click()
        else:
            await prompt_box.press("Enter")

        await asyncio.sleep(1)
        if (await prompt_box.evaluate("el => el.isContentEditable ? el.innerText : el.value")).strip():
            await prompt_box.press("Enter")
            await asyncio.sleep(1)
            if (await prompt_box.evaluate("el => el.isContentEditable ? el.innerText : el.value")).strip():
                raise ChatGPTWebUnavailableError(
                    f"Prompt remained in the composer after send (URL: {page.url})."
                )

        try:
            await page.wait_for_function(
                """args => [...document.querySelectorAll(args.selector)].filter(el =>
                    el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden'
                ).length > args.count || location.search.includes('noauth_recent_chat_failed=1')""",
                arg={
                    "count": previous_count,
                    "selector": 'section[aria-label="DIL content"]' if self.guest_mode else '[data-markdown-text-style="assistant-message"]',
                },
                timeout=timeout_ms,
            )
        except PlaywrightTimeoutError as exc:
            page_tail = (await page.locator("body").inner_text())[-350:]
            await self._raise_if_blocked(page, body_text=page_tail)
            raise ChatGPTWebUnavailableError(
                f"No assistant response appeared within {timeout_ms // 1000}s "
                f"(URL: {page.url}; page tail: {page_tail!r})."
            ) from exc

        if self.guest_mode and "noauth_recent_chat_failed=1" in page.url:
            raise ChatGPTWebUnavailableError(
                "ChatGPT guest chat failed and returned to the home page; no answer was produced."
            )

        # ChatGPT can append a hidden animation/overlay node after the visible reply.
        # A plain `.last` would wait forever for that hidden node.
        last_message = assistant_messages.last
        await last_message.wait_for(state="visible", timeout=5_000)
        await self._wait_for_generation_to_finish(page, timeout_ms=timeout_ms)
        code_blocks = last_message.locator('pre code' if self.guest_mode else '[data-code-block="true"]')
        if await code_blocks.count():
            copied_blocks: list[str] = []
            for block in await code_blocks.all():
                if self.guest_mode:
                    code = (await block.inner_text()).strip()
                    hint = (await block.get_attribute("class") or "").lower()
                    language = "json" if "json" in hint or code.lstrip().startswith(("{", "[")) else "python"
                    copied_blocks.append(f"```{language}\n{code}\n```")
                    continue
                raw_block = await block.inner_text()
                raw_lines = raw_block.splitlines()
                label = raw_lines[0].strip().lower() if raw_lines else ""
                async with self._clipboard_lock:
                    copy_button = block.get_by_role(
                        "button", name=re.compile(r"^(Copy code|Sao chép mã)$", re.IGNORECASE)
                    )
                    await copy_button.wait_for(state="attached", timeout=5_000)
                    await copy_button.evaluate("element => element.click()")
                    await asyncio.sleep(0.2)
                    code = await page.evaluate("navigator.clipboard.readText()")
                if not code:
                    raise ChatGPTWebUnavailableError("ChatGPT returned an empty code block.")
                language = "json" if label == "json" else "python" if label in {"python", "py"} else ""
                copied_blocks.append(f"```{language}\n{code}\n```")
            content = "\n\n".join(copied_blocks)
        else:
            content = (await last_message.inner_text()).strip()
        if not content:
            raise RuntimeError("ChatGPT Web returned an empty assistant message.")
        self._raise_if_blocked_text(content)
        return content

    async def _raise_if_blocked(self, page: Page, *, body_text: str | None = None) -> None:
        text = body_text
        if text is None:
            try:
                text = await page.locator("body").inner_text()
            except Exception:
                return
        self._raise_if_blocked_text(text)

    @staticmethod
    def _raise_if_blocked_text(text: str) -> None:
        normalized = text.casefold()
        blocked_markers = (
            "our systems have detected unusual activity",
            "unusual activity detected",
            "unusual activity has been detected",
            "we detect suspicious activity",
            "usage limit reached",
            "message limit reached",
            "anonymous message limit",
        )
        marker = next((item for item in blocked_markers if item in normalized), None)
        if marker:
            raise ChatGPTWebBlockedError(
                f"ChatGPT restricted this session ({marker}). Stop automation and retry only after manual account/network checks."
            )

    async def _wait_for_generation_to_finish(self, page: Page, *, timeout_ms: int | None = None) -> None:
        timeout_ms = timeout_ms or self.response_timeout_ms
        stop = page.locator('button[data-testid="stop-button"]').or_(
            page.get_by_role(
                "button",
                name=re.compile(r"stop generating|stop response|^stop$|dừng tạo|dừng phản hồi|^dừng$|ngừng", re.IGNORECASE),
            )
        )
        deadline = asyncio.get_running_loop().time() + timeout_ms / 1000
        stable_since: float | None = None
        previous_text = ""
        last_stop_visible: bool | None = None
        last_observation_error: str | None = None
        while asyncio.get_running_loop().time() < deadline:
            if page.is_closed():
                raise ChatGPTWebUnavailableError("ChatGPT Web browser tab closed during response generation.")
            try:
                message = self._assistant_messages(page).last
                current_text = (await message.inner_text()).strip()
                stop_visible = any([await item.is_visible() for item in await stop.all()])
                last_stop_visible = stop_visible
                if current_text and current_text == previous_text and not stop_visible:
                    stable_since = stable_since or asyncio.get_running_loop().time()
                    if asyncio.get_running_loop().time() - stable_since >= 12.0:
                        return
                else:
                    stable_since = None
                previous_text = current_text
            except Exception as exc:
                stable_since = None
                last_observation_error = str(exc)[:300]
            await asyncio.sleep(0.5)
        await self._raise_if_blocked(page)
        raise TimeoutError(
            "Timed out waiting for ChatGPT Web to finish its response "
            f"(visible_text_chars={len(previous_text)}, stop_visible={last_stop_visible}, "
            f"last_observation_error={last_observation_error!r}, URL={page.url})."
        )

    @staticmethod
    def _prompt_box(page: Page):
        return page.locator(
            '#prompt-textarea, [contenteditable="true"][aria-label="Ask ChatGPT"], '
            '[contenteditable="true"][aria-label="Chat with ChatGPT"], '
            '[contenteditable="true"][aria-label="Hỏi ChatGPT"], '
            'textarea[aria-label="Chat with ChatGPT"], '
            'textarea[aria-label="Hỏi ChatGPT"], '
            '[role="textbox"][aria-label="Hỏi ChatGPT"]'
        ).first

    def _assistant_messages(self, page: Page):
        selector = 'section[aria-label="DIL content"]' if self.guest_mode else '[data-markdown-text-style="assistant-message"]'
        return page.locator(f"{selector}:visible")

    async def _wait_for_prompt(self, page: Page, *, timeout_sec: float = 20) -> None:
        deadline = asyncio.get_running_loop().time() + timeout_sec
        challenge_since: float | None = None
        signed_out_since: float | None = None
        while asyncio.get_running_loop().time() < deadline:
            if page.is_closed():
                raise ChatGPTWebUnavailableError("ChatGPT Web browser tab closed before the prompt appeared.")
            try:
                login_button = page.get_by_role(
                    "button", name=re.compile(r"^(Đăng nhập|Log in)$", re.IGNORECASE)
                )
                signed_out_visible = (
                    not self.guest_mode and await login_button.count() > 0
                    and await login_button.first.is_visible()
                )
                if signed_out_visible:
                    signed_out_since = signed_out_since or asyncio.get_running_loop().time()
                    if asyncio.get_running_loop().time() - signed_out_since >= 8:
                        raise ChatGPTWebUnavailableError("ChatGPT Web session is signed out; sign in in the profile browser.")
                else:
                    signed_out_since = None
                if not signed_out_visible and await self._prompt_box(page).is_visible():
                    return
                title = (await page.title()).lower()
                challenge_visible = (
                    "just a moment" in title
                    or "chờ một chút" in title
                    or await page.locator('input[name="cf-turnstile-response"]').count() > 0
                )
                if challenge_visible:
                    challenge_since = challenge_since or asyncio.get_running_loop().time()
                    if asyncio.get_running_loop().time() - challenge_since >= min(3, timeout_sec):
                        raise ChatGPTWebBlockedError(
                            "ChatGPT Web is showing a Cloudflare browser verification page. "
                            "Stop automated access until the verification issue is resolved."
                        )
                else:
                    challenge_since = None
            except ChatGPTWebUnavailableError:
                raise
            except Exception:
                # The page may be navigating during sign-in.
                pass
            await asyncio.sleep(1)
        try:
            page_tail = (await page.locator("body").inner_text())[-300:]
        except Exception:
            page_tail = "<unavailable>"
        raise ChatGPTWebUnavailableError(
            f"ChatGPT Web prompt did not appear within {timeout_sec:g} seconds "
            f"(last URL: {page.url}; page tail: {page_tail!r})."
        )

    async def _restart_context(self) -> None:
        """Close the current persistent Chromium context and launch it again."""
        if self._context is not None:
            await self._context.close()
            self._context = None
            self._pages.clear()
        if self._playwright is not None:
            await self._playwright.stop()
            self._playwright = None
        await self._ensure_context()

    def summary_stats(self) -> list[dict[str, Any]]:
        return [{"backend": "chatgpt_web", "profile_dir": str(self.profile_dir), "tabs": len(self._pages)}]

    async def close(self) -> None:
        if self._context is not None:
            await self._context.close()
            self._context = None
            self._pages.clear()
        if self._playwright is not None:
            await self._playwright.stop()
            self._playwright = None
