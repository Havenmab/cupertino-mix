
import json
p='/home/ubuntu/Documents/deepseek-harness/default-workspace/automix-bundle/02-data/TransitionStyles.json'
d=json.load(open(p))
for e in d:
    print('%2d  %s' % (e['id'], e.get('name')))
