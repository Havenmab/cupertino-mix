
import json,glob,sys
paths=glob.glob('/home/ubuntu/Documents/deepseek-harness/default-workspace/automix-bundle/**/*.json',recursive=True)
print('json files:',len(paths))
for p in paths[:20]: print('  ',p.split('/')[-1])
