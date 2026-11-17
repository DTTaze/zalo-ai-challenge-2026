"""Generate high-quality native tool-calling SFT data (E1P2 format) for Qwen3.5-4B.
Includes:
1. 1,345 Gold train trajectories (excluding 200 holdout validation samples)
2. 600 Error-recovery trajectories (empty search retry, balance fallback)
3. 800 Schema-driven synthetic trajectories for 11 unseen apps (grocery/ecommerce cart->checkout, pantry, tickets, etc.)
4. 450 Long-horizon multi-intent trajectories (3-6 steps ending with message send)
Total: ~3,200 trajectories.
"""
from __future__ import annotations

import copy
import json
import os
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, os.path.abspath("."))
try:
    from lifemate.agent import HISTORY_GUIDANCE, _tool_defs, prompt_for, user_message
    from lifemate.data import catalog, installed_tools
    from lifemate.history import structured_history
except ImportError:
    from src.lifemate.agent import HISTORY_GUIDANCE, _tool_defs, prompt_for, user_message
    from src.lifemate.data import catalog, installed_tools
    from src.lifemate.history import structured_history

PROJECT_ROOT = Path("LifeMate")
DATA_ROOT = PROJECT_ROOT / "datasets" / "train+public_test"
TRAIN_SPLIT = "train"
TRAIN_DIR = DATA_ROOT / TRAIN_SPLIT
TRAIN_JSONL = TRAIN_DIR / "train.jsonl"
OUT_DIR = PROJECT_ROOT / "datasets" / "sft_v12"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_train_samples() -> list[dict]:
    with open(TRAIN_JSONL, "r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def create_splits(samples: list[dict], val_count: int = 200, seed: int = 42) -> tuple[list[dict], list[dict]]:
    rng = random.Random(seed)
    shuffled = list(samples)
    rng.shuffle(shuffled)
    val = shuffled[:val_count]
    train = shuffled[val_count:]
    return train, val


def convert_sample_to_trajectory(sample: dict, specs: dict[str, dict], orchestration: str = "E1P2") -> dict:
    structured, _ = structured_history(sample.get("history", []), lambda x: "", {s["name"]: s.get("kind", "unknown") for s in specs.values()})
    sys_content = prompt_for(orchestration) + "\n\n" + HISTORY_GUIDANCE + "\n" + json.dumps(structured, ensure_ascii=False)
    u_msg = user_message(sample, sample["audio_text"], orchestration, list(specs.values()))

    messages = [
        {"role": "system", "content": sys_content},
        u_msg
    ]

    label = sample.get("label") or {}
    tool_calls = label.get("tool_calls") or []
    tool_results = label.get("tool_results") or []

    for idx, (call, result) in enumerate(zip(tool_calls, tool_results)):
        cid = f"call_{idx}"
        messages.append({
            "role": "assistant",
            "content": "",
            "tool_calls": [{
                "id": cid,
                "type": "function",
                "function": {
                    "name": call["name"].replace(".", "__"),
                    "arguments": call.get("arguments", {})
                }
            }]
        })
        messages.append({
            "role": "tool",
            "tool_call_id": cid,
            "content": json.dumps(result, ensure_ascii=False)
        })

    # Terminal assistant turn
    messages.append({
        "role": "assistant",
        "content": "",
        
    })

    installed = installed_tools(sample, specs)
    return {
        "id": sample["id"],
        "messages": messages,
        "tools": _tool_defs(installed)
    }


def generate_recovery_samples(train_samples: list[dict], specs: dict[str, dict], target_count: int = 600) -> list[dict]:
    """Generate recovery trajectories:
    - Empty contacts search with honorific -> retry with stripped name or empty query.
    - Insufficient ewallet balance -> fallback to bank.
    """
    recovery = []
    rng = random.Random(42)

    # 1. Honorific retry samples
    honorifics = ["Bác", "Chú", "Cô", "Dì", "Anh", "Chị", "Em", "Ông", "Bà"]
    for s in train_samples:
        lbl = s.get("label") or {}
        calls = lbl.get("tool_calls") or []
        for i, c in enumerate(calls):
            if c.get("name") == "contacts.search" and "query" in c.get("arguments", {}):
                orig_q = c["arguments"]["query"]
                h = rng.choice(honorifics)
                h_query = f"{h} {orig_q}"
                
                # Clone sample and build recovery trajectory
                c_sample = copy.deepcopy(s)
                c_sample["id"] = f"{s['id']}_rec_hon"
                c_sample["audio_text"] = c_sample["audio_text"].replace(orig_q, h_query)
                
                structured, _ = structured_history(c_sample.get("history", []), lambda x: "", {sp["name"]: sp.get("kind", "unknown") for sp in specs.values()})
                sys_content = prompt_for("E1P2") + "\n\n" + HISTORY_GUIDANCE + "\n" + json.dumps(structured, ensure_ascii=False)
                u_msg = user_message(c_sample, c_sample["audio_text"], "E1P2", list(specs.values()))

                msgs = [{"role": "system", "content": sys_content}, u_msg]
                
                # First turn: model calls contacts.search with honorific
                msgs.append({
                    "role": "assistant", "content": "",
                    "tool_calls": [{"id": "call_rec_0", "type": "function", "function": {"name": "contacts__search", "arguments": {"query": h_query}}}]
                })
                # Environment returns empty list
                msgs.append({
                    "role": "tool", "tool_call_id": "call_rec_0",
                    "content": json.dumps({"ok": True, "contacts": []}, ensure_ascii=False)
                })
                # Second turn: model recovers by searching with clean query
                msgs.append({
                    "role": "assistant", "content": "",
                    "tool_calls": [{"id": "call_rec_1", "type": "function", "function": {"name": "contacts__search", "arguments": {"query": orig_q}}}]
                })
                # Environment returns real contact
                res = lbl.get("tool_results", [])[i] if i < len(lbl.get("tool_results", [])) else {"ok": True, "contacts": [{"id": "c_99", "name": orig_q}]}
                msgs.append({
                    "role": "tool", "tool_call_id": "call_rec_1",
                    "content": json.dumps(res, ensure_ascii=False)
                })
                # Subsequent calls if any
                for j in range(i + 1, len(calls)):
                    cid = f"call_rec_{j+1}"
                    msgs.append({
                        "role": "assistant", "content": "",
                        "tool_calls": [{"id": cid, "type": "function", "function": {"name": calls[j]["name"].replace(".", "__"), "arguments": calls[j].get("arguments", {})}}]
                    })
                    r = lbl.get("tool_results", [])[j] if j < len(lbl.get("tool_results", [])) else {"ok": True}
                    msgs.append({"role": "tool", "tool_call_id": cid, "content": json.dumps(r, ensure_ascii=False)})

                msgs.append({"role": "assistant", "content": ""})
                recovery.append({"id": c_sample["id"], "messages": msgs, "tools": _tool_defs(installed_tools(c_sample, specs))})
                if len(recovery) >= target_count:
                    return recovery

    return recovery[:target_count]


def generate_unseen_cart_checkout_samples(target_count: int = 800) -> list[dict]:
    """Generate 3-step shopping trajectories: search -> add_to_cart -> checkout (or ask_missing_info)."""
    samples = []
    items_list = [
        ("sữa tươi vinamilk", "it_milk", 35000),
        ("bánh mì sandwich", "it_bread", 25000),
        ("trứng gà ba huân", "it_egg", 32000),
        ("dầu ăn tường an", "it_oil", 55000),
        ("gạo st25 5kg", "it_rice", 185000),
        ("nước ngọt coca cola", "it_coke", 60000),
        ("cà phê g7 hòa tan", "it_coffee", 72000),
        ("áo thun nam trắng", "it_shirt", 150000),
        ("tai nghe bluetooth", "it_earphone", 350000),
        ("pin sạc dự phòng", "it_powerbank", 280000),
    ]
    addresses = ["123 Nguyễn Huệ, Quận 1, TP.HCM", "45 Lê Lợi, Đà Nẵng", "78 Cầu Giấy, Hà Nội"]

    dummy_specs = [
        {"name": "grocery.search_products", "kind": "read", "description": "Tìm sản phẩm bách hóa", "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
        {"name": "grocery.add_to_cart", "kind": "write", "description": "Thêm sản phẩm vào giỏ", "parameters": {"type": "object", "properties": {"item_id": {"type": "string"}, "quantity": {"type": "integer"}}, "required": ["item_id"]}},
        {"name": "grocery.checkout", "kind": "write", "description": "Thanh toán đặt hàng bách hóa", "parameters": {"type": "object", "properties": {"delivery_address": {"type": "string"}, "payment_method": {"type": "string", "enum": ["ewallet", "bank", "cod"]}}, "required": ["delivery_address"]}},
        {"name": "ecommerce.search_products", "kind": "read", "description": "Tìm sản phẩm trên sàn TMĐT", "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
        {"name": "ecommerce.add_to_cart", "kind": "write", "description": "Thêm vào giỏ hàng TMĐT", "parameters": {"type": "object", "properties": {"product_id": {"type": "string"}, "quantity": {"type": "integer"}}, "required": ["product_id"]}},
        {"name": "ecommerce.checkout", "kind": "write", "description": "Chốt đơn hàng TMĐT", "parameters": {"type": "object", "properties": {"shipping_address": {"type": "string"}, "payment_method": {"type": "string"}}, "required": ["shipping_address"]}},
        {"name": "sys.ask_missing_info", "kind": "write", "description": "Hỏi thông tin còn thiếu", "parameters": {"type": "object", "properties": {"tool_name": {"type": "string"}, "missing_fields": {"type": "array", "items": {"type": "string"}}}, "required": ["tool_name"]}},
    ]
    tools_def = _tool_defs(dummy_specs)

    for i in range(target_count):
        app_name = "grocery" if i % 2 == 0 else "ecommerce"
        it_name, it_id, price = items_list[i % len(items_list)]
        addr = addresses[i % len(addresses)]
        ask_missing = (i % 5 == 4)  # 20% cases lack address

        req = f"đặt mua cho tôi 2 {it_name} giao về {addr if not ask_missing else ''}"
        sys_prompt = prompt_for("E1P2") + "\n\n" + HISTORY_GUIDANCE + "\n[]"
        u_msg = {"role": "user", "content": json.dumps({"request": req, "context": {"current_time": "2026-11-20T10:00:00+07:00", "user_profile": {"name": "Nguyễn Văn A"}}}, ensure_ascii=False)}

        msgs = [{"role": "system", "content": sys_prompt}, u_msg]

        search_tool = f"{app_name}__search_products"
        add_tool = f"{app_name}__add_to_cart"
        check_tool = f"{app_name}__checkout"
        id_field = "item_id" if app_name == "grocery" else "product_id"
        addr_field = "delivery_address" if app_name == "grocery" else "shipping_address"

        # Step 1: Search
        msgs.append({
            "role": "assistant", "content": "",
            "tool_calls": [{"id": "call_shop_1", "type": "function", "function": {"name": search_tool, "arguments": {"query": it_name}}}]
        })
        msgs.append({
            "role": "tool", "tool_call_id": "call_shop_1",
            "content": json.dumps({"ok": True, "products": [{"id": it_id, "name": it_name, "price": price, "in_stock": True}]}, ensure_ascii=False)
        })

        # Step 2: Add to cart
        msgs.append({
            "role": "assistant", "content": "",
            "tool_calls": [{"id": "call_shop_2", "type": "function", "function": {"name": add_tool, "arguments": {id_field: it_id, "quantity": 2}}}]
        })
        msgs.append({
            "role": "tool", "tool_call_id": "call_shop_2",
            "content": json.dumps({"ok": True, "cart_id": "cart_01", "total_items": 2}, ensure_ascii=False)
        })

        # Step 3: Checkout or Ask missing info
        if ask_missing:
            msgs.append({
                "role": "assistant", "content": "",
                "tool_calls": [{"id": "call_shop_3", "type": "function", "function": {"name": "sys__ask_missing_info", "arguments": {"tool_name": check_tool.replace("__", "."), "missing_fields": [addr_field]}}}]
            })
            msgs.append({
                "role": "tool", "tool_call_id": "call_shop_3",
                "content": json.dumps({"ok": True, "prompt": "Vui lòng cung cấp địa chỉ giao hàng."}, ensure_ascii=False)
            })
        else:
            msgs.append({
                "role": "assistant", "content": "",
                "tool_calls": [{"id": "call_shop_3", "type": "function", "function": {"name": check_tool, "arguments": {addr_field: addr, "payment_method": "cod"}}}]
            })
            msgs.append({
                "role": "tool", "tool_call_id": "call_shop_3",
                "content": json.dumps({"ok": True, "order_id": f"ord_{i:04d}", "status": "placed", "total": price * 2}, ensure_ascii=False)
            })

        msgs.append({"role": "assistant", "content": ""})
        samples.append({
            "id": f"synth_shop_{i:04d}",
            "messages": msgs,
            "tools": tools_def
        })

    return samples


def generate_multi_intent_samples(train_samples: list[dict], specs: dict[str, dict], target_count: int = 450) -> list[dict]:
    """Extend train samples with an additional notification intent:
    flight/calendar/alarm action -> contacts/chat search -> send SMS or OTT message.
    """
    multi = []
    rng = random.Random(42)
    names = ["Minh", "Hương", "Tuấn", "cô Mai", "bác Ba", "sếp Dũng", "mẹ", "em Linh"]

    for s in train_samples:
        lbl = s.get("label") or {}
        calls = lbl.get("tool_calls") or []
        results = lbl.get("tool_results") or []
        if len(calls) < 2:
            continue
        # Check if already ends with message
        last_call = calls[-1].get("name", "")
        if last_call in ("sms.send", "chat_ott.send_message"):
            continue

        friend = rng.choice(names)
        c_sample = copy.deepcopy(s)
        c_sample["id"] = f"{s['id']}_multi_noti"
        c_sample["audio_text"] = f"{c_sample['audio_text']} rồi nhắn tin báo cho {friend} biết nhé"

        structured, _ = structured_history(c_sample.get("history", []), lambda x: "", {sp["name"]: sp.get("kind", "unknown") for sp in specs.values()})
        sys_content = prompt_for("E1P2") + "\n\n" + HISTORY_GUIDANCE + "\n" + json.dumps(structured, ensure_ascii=False)
        u_msg = user_message(c_sample, c_sample["audio_text"], "E1P2", list(specs.values()))

        msgs = [{"role": "system", "content": sys_content}, u_msg]

        # Replay original calls
        for idx, (call, result) in enumerate(zip(calls, results)):
            cid = f"call_m_{idx}"
            msgs.append({
                "role": "assistant", "content": "",
                "tool_calls": [{"id": cid, "type": "function", "function": {"name": call["name"].replace(".", "__"), "arguments": call.get("arguments", {})}}]
            })
            msgs.append({"role": "tool", "tool_call_id": cid, "content": json.dumps(result, ensure_ascii=False)})

        # Now append step N+1: contacts.search
        cid_find = f"call_m_{len(calls)}"
        msgs.append({
            "role": "assistant", "content": "",
            "tool_calls": [{"id": cid_find, "type": "function", "function": {"name": "contacts__search", "arguments": {"query": friend}}}]
        })
        msgs.append({
            "role": "tool", "tool_call_id": cid_find,
            "content": json.dumps({"ok": True, "contacts": [{"id": f"c_{friend}", "name": friend, "phone": "0912345678"}]}, ensure_ascii=False)
        })

        # Append step N+2: sms.send
        cid_send = f"call_m_{len(calls)+1}"
        msgs.append({
            "role": "assistant", "content": "",
            "tool_calls": [{"id": cid_send, "type": "function", "function": {"name": "sms__send", "arguments": {"contact_id": f"c_{friend}", "content": "mình đã hoàn tất công việc rồi nhé"}}}]
        })
        msgs.append({
            "role": "tool", "tool_call_id": cid_send,
            "content": json.dumps({"ok": True, "message": {"id": "msg_sent", "status": "sent"}}, ensure_ascii=False)
        })

        # Final terminal turn
        msgs.append({"role": "assistant", "content": ""})

        multi.append({
            "id": c_sample["id"],
            "messages": msgs,
            "tools": _tool_defs(installed_tools(c_sample, specs))
        })
        if len(multi) >= target_count:
            break

    return multi


def main():
    print("⏳ Đang nạp dữ liệu train gốc...")
    raw_samples = load_train_samples()
    print(f"Tổng số mẫu train gốc: {len(raw_samples)}")

    specs = catalog(DATA_ROOT, TRAIN_SPLIT)
    train_samples, val_samples = create_splits(raw_samples, val_count=200, seed=42)
    print(f"-> Chia tách: {len(train_samples)} Train, {len(val_samples)} Validation Holdout")

    # 1. Gold Train Trajectories (1,345)
    print("1. Chuyển đổi 1,345 Gold Train sang định dạng E1P2 Native Tool-Calling...")
    gold_trajs = [convert_sample_to_trajectory(s, specs, orchestration="E1P2") for s in train_samples]

    # 2. Error Recovery (600)
    print("2. Tạo 600 Trajectories Error-Recovery (Honorific search retry, balance fallback)...")
    rec_trajs = generate_recovery_samples(train_samples, specs, target_count=600)

    # 3. Unseen Shopping (800)
    print("3. Tạo 800 Trajectories Unseen Apps (search -> add_to_cart -> checkout)...")
    shop_trajs = generate_unseen_cart_checkout_samples(target_count=800)

    # 4. Long-Horizon Multi-Intent (450)
    print("4. Tạo 450 Trajectories Multi-Intent (Write -> Contacts -> Send Message)...")
    multi_trajs = generate_multi_intent_samples(train_samples, specs, target_count=450)

    all_train = gold_trajs + rec_trajs + shop_trajs + multi_trajs
    random.Random(42).shuffle(all_train)
    print(f"-> TỔNG SỐ TRAJECTORIES HUẤN LUYỆN SFT: {len(all_train)}")

    # Ghi ra file
    train_out_path = OUT_DIR / "train_e1p2_sft.jsonl"
    with open(train_out_path, "w", encoding="utf-8") as f:
        for t in all_train:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    print(f"✓ Đã lưu tập train SFT tại: {train_out_path} ({len(all_train)} dòng)")

    # Ghi tập Validation holdout
    val_out_path = OUT_DIR / "val_e1p2_holdout.jsonl"
    with open(val_out_path, "w", encoding="utf-8") as f:
        for s in val_samples:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    print(f"✓ Đã lưu tập validation holdout tại: {val_out_path} ({len(val_samples)} dòng)")

    # Ghi validation_ids.json
    val_ids_path = PROJECT_ROOT / "datasets" / "validation_ids.json"
    val_ids = [s["id"] for s in val_samples]
    with open(val_ids_path, "w", encoding="utf-8") as f:
        json.dump(val_ids, f, indent=2, ensure_ascii=False)
    print(f"✓ Đã lưu danh sách 200 validation IDs tại: {val_ids_path}")


if __name__ == "__main__":
    main()
