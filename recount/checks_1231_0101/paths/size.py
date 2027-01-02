import json,sys,re
exec(open('pair.py').read().split("for m in ('q4'")[0])
print('--- harmful texts with harmless paths, T per path')
for m in ('q4','q9','g4'):
    for s in 'RN':
        rows=load(m,'M'); own=avg(bym(rows,lambda r:gain(r,'M',s)))
        d={X:bym(rows,lambda r,X=X:gain(r,X,s)) for X in 'PAL'}
        print(m,s,'own gain %.2f'%own,{X:round(avg(v)/own,2) for X,v in d.items()})
print('--- pooled harmless texts: all three models, per path type, mean loss kept')
for m in ('q4','q9','g4'):
    for s in 'RN':
        o=[]
        for Y in 'PAL':
            rows=load(m,Y); o.append(Y+':'+' '.join(f"{X}{avg(bym(rows,lambda r,X=X:r['v'][f'{X}_{s}'][1])):.2f}" for X in 'MPAL'))
        print(m,s,' | '.join(o))
