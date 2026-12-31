"""Optional human play-test: python play.py output/final-1.json."""
import json,sys,re
from engine import points
def play(path):
    p=json.load(open(path)); solved=set(); filled={}
    def show():
        print('   '+' '.join(map(str,range(1,10))))
        for r,row in enumerate(p['grid']):
            print(f'{r+1:2} '+' '.join('■' if ch=='#' else filled.get((r,c),'·') for c,ch in enumerate(row)))
        for w in p['words']:
            status='✓' if w['id'] in solved else ' '
            print(f'{status} {w["id"]:>3} ({w["row"]},{w["col"]}; {len(w["answer"])} letters): {w["clue"]}')
    while len(solved)<8:
        show()
        guess=input('Enter ID + guess (e.g. 1A WORD), or quit: ').strip()
        if guess.lower() in ('q','quit'):break
        fields=guess.split(maxsplit=1)
        if len(fields)!=2:continue
        id,value=fields[0].upper(),re.sub('[^A-Z]','',fields[1].upper())
        entry=next((w for w in p['words'] if w['id']==id),None)
        if not entry:print('Unknown entry.');continue
        if value==entry['answer']:
            solved.add(id)
            for r,c,ch in points(value,entry['row']-1,entry['col']-1,entry['direction']):filled[r,c]=ch
            print('Correct!')
        else:print('Not quite; try another clue.')
    print(f'Solved {len(solved)}/8')
if __name__=='__main__':play(sys.argv[1] if len(sys.argv)>1 else 'output/final-1.json')
