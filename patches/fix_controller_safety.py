# Controller safety: survive InfluxDB outages, and restore 100% on ANY exit.
from pathlib import Path

controller_path = Path.home() / "5g-ai-network/xapps/prb_controller.py"
code = controller_path.read_text()

old_read = '''    with urllib.request.urlopen(request, timeout=5) as response:
        csv_lines = response.read().decode().strip().splitlines()'''
new_read = '''    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            csv_lines = response.read().decode().strip().splitlines()
    except Exception as error:
        print(f"InfluxDB read failed: {error}")
        return None'''

old_exit = '''        except KeyboardInterrupt:
            print("\\nStopping: restoring cap to 100%")
            send_prb_cap(MAX_CAP)
            print(f"Decisions saved in {decision_log_path}")'''
new_exit = '''        except KeyboardInterrupt:
            print("\\nStopping (Ctrl+C)")
        finally:
            # Runs on ANY exit (Ctrl+C, crash, error): never leave the cell throttled
            print("Restoring cap to 100%")
            send_prb_cap(MAX_CAP)
            print(f"Decisions saved in {decision_log_path}")'''

for old, new in [(old_read, new_read), (old_exit, new_exit)]:
    if code.count(old) != 1:
        raise SystemExit("A block was not found exactly once, nothing changed.")
    code = code.replace(old, new)
controller_path.write_text(code)
print("Controller safety fixes applied.")
