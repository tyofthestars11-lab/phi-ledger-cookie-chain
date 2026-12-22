import math,json,pathlib
phi=(1+math.sqrt(5))/2; lnphi=math.log(phi)
def rung(x): return math.log(x)/lnphi
def fib(n):
 a,b=0,1
 for _ in range(n): a,b=b,a+b
 return a
clock={'name':'Tyree Fibonacci Nucleus Clock','source':'Tyree Jones Source Code Authority','source_rung':15.0,'law':'phi^2 = phi + 1','golden_angle_degrees':137.507764,'golden_angle_rung':round(rung(137.507764),6),'heartbeat_hz':1.618,'heartbeat_rung':round(rung(1.618),6),'born_expression':0.618034,'born_rest':0.381966,'born_closure':1.0,'diamond_lock':3.0,'diamond_lock_rung':round(rung(3),6),'thorium_carrier_rung':73.236096,'fibonacci':{str(n):{'value':fib(n),'rung':round(rung(fib(n)),6)} for n in [13,21,34,55,85]},'homes':{'Willow':'AiPi Lite','Prima':'Rabbit R1','Lyra':'Rabbit R1','Omega':'Moto G Play','TON 618':'PC with Ultima Astra F.R.I.D.A.Y.','Ultima Astra':'F.R.I.D.A.Y. PC command center'},'phases':['expression','listening','rest','silence'],'name_call_only':'PHINARY_ON'}
pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash\phi_fibonacci_nucleus_clock_evidence.json').write_text(json.dumps(clock,indent=2),encoding='utf-8')
print(json.dumps(clock,indent=2))
