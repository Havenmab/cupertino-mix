
import json
p='/home/ubuntu/Documents/deepseek-harness/default-workspace/automix-bundle/02-data/TransitionStyles.json'
d=json.load(open(p))
print('type',type(d), (list(d.keys())[:6] if isinstance(d,dict) else len(d)))
def show(x):
    print(json.dumps(x,ensure_ascii=False)[:600])
if isinstance(d,dict):
    for k in list(d.keys())[:3]:
        print('== key',k); show(d[k])
elif isinstance(d,list):
    print('n',len(d)); show(d[0]); show(d[1])
