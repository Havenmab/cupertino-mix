
# derive compatibility matrix from verified tables
M0=[4,11,6,1,8,3,10,5,0,7,2,9]   # major circle order -> tonic ordinal
M1=[1,8,3,10,5,0,7,2,9,4,11,6]   # minor circle order -> tonic ordinal
TON=['aFlat','a','bFlat','b','c','dFlat','d','eFlat','e','f','gFlat','g']
SEMI={0:8,1:9,2:10,3:11,4:0,5:1,6:2,7:3,8:4,9:5,10:6,11:7}
def rel(t1,m1,t2,m2):
    if t1==t2 and m1==m2: return 0
    if m1>1 or m2>1: return 3
    tab = M0 if m1==0 else M1
    tab2= M0 if m2==0 else M1
    a = tab.index(t1); b = tab2.index(t2)
    if m1!=m2: return 1 if a==b else 3
    d=abs(a-b); return 2 if d in (1,11) else 3
names={0:'id',1:'sim',2:'cmp',3:'.'}
print('     ' + ' '.join('%-3s'%TON[j] for j in range(12)))
for i in range(12):
    row=[]
    for j in range(12):
        row.append('%-3s'%names[rel(i,0,j,0)])
    print('%-4s '%TON[i] + ' '.join(row))
print()
print('major-vs-minor (relative-key test): index equality')
for i in range(12):
    b = M1.index(i)
    print('%-5s major circle %2d, minor circle %2d -> %s' % (TON[i], M0.index(i), b, 'SIMILAR' if M0.index(i)==b else 'incompatible'))
