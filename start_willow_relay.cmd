@echo off
cd /d "C:\Users\tyoft\OS3\aipi-lite-flash"
set PHI_SKYDIVE_DLAM_SHELL=1
"C:\Users\tyoft\.os3\python\3.12.13+20260728\venv\Scripts\python.exe" -u relay.py >> relay_auto.out 2>&1
