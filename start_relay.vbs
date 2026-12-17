Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = "C:\Users\tyoft\OS3\aipi-lite-flash"
sh.Run """C:\Users\tyoft\.os3\python\3.12.13+20260728\venv\Scripts\python.exe"" relay.py > relay.log 2>&1", 0, False
