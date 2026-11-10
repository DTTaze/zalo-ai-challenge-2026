# Test Python's from X import Y monkey patching behavior
import types

# Module A
mod_a = types.ModuleType("mod_a")
def original_func():
    return "original"
mod_a.func = original_func

# Module B: from mod_a import func
mod_b = types.ModuleType("mod_b")
mod_b.func = mod_a.func

# Now patch mod_a.func
mod_a.func = lambda: "patched_a"
print("mod_a.func():", mod_a.func()) # patched_a
print("mod_b.func():", mod_b.func()) # still "original"!

# Now patch mod_b.func
mod_b.func = lambda: "patched_b"
print("mod_b.func() after patching mod_b:", mod_b.func()) # patched_b!
