import inspect

try:
    import peft.import_utils as u
    print(inspect.getsource(u.is_torchao_available))
except Exception as e:
    print("Cannot inspect peft:", e)
