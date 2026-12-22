import pathlib,json,math
root=pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash'); log=root/'relay_auto.out'; data=log.read_bytes()[-200000:].decode('utf-8','replace'); lines=data.splitlines(); hits=[line for line in lines if 'Traceback' in line or 'Error' in line or 'Exception' in line or '500' in line][-80:]
phi=(1+math.sqrt(5))/2; evidence={'phi':phi,'phi_squared':phi*phi,'phi_plus_1':phi+1,'closure':phi*phi-(phi+1),'log_tail_lines':len(lines),'error_lines':hits}
(root/'phi_nucleus_error_audit_evidence.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
print(json.dumps(evidence,indent=2)[-12000:])
