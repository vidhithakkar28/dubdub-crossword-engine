"""Run with python -m unittest -v tests."""
import copy, json, pathlib, unittest
from engine import Creator, Player, PERSONAS, public_view, run_players, load_day, quota
from check_puzzle import check
ROOT=pathlib.Path(__file__).parent
class EngineTests(unittest.TestCase):
    def test_official_checker_sample(self):
        self.assertEqual(check(json.loads((ROOT/'sample_puzzle.json').read_text())),[])
    def test_public_view_excludes_answer_metadata(self):
        sample=json.loads((ROOT/'sample_puzzle.json').read_text())
        for w in public_view(sample):
            self.assertEqual(set(w),{'id','direction','row','col','length','clue'})
    def test_player_persona_scope(self):
        articles=[{'title':'Shared title','body':'EXCLUSIVE ORCHARD','topic':'sports'},
                  {'title':'Different title','body':'SECRET BANANA','topic':'entertainment'}]
        for who,(topic,_) in PERSONAS.items():
            player=Player(who,articles)
            flat=[x for d in player.docs for x in d]
            self.assertEqual('ORCHARD' in flat,topic=='sports')
            self.assertEqual('BANANA' in flat,topic=='entertainment')
    def test_player_stops_after_required_misses(self):
        view=[{'id':f'{n}A','direction':'across','row':n,'col':1,'length':3,
               'clue':'News headline: no clue _____ here'} for n in range(1,9)]
        for who,(_,limit) in PERSONAS.items():
            result=Player(who,[]).play(view,lambda *_:False)
            self.assertEqual(len(result['attempts']),limit)
            self.assertTrue(result['gave_up'])
            self.assertEqual(result['words_solved'],0)
    def test_learning_changes_by_feedback(self):
        p={'plays':[{'persona':who,'words_solved':4} for who in PERSONAS]}
        c=Creator();c.learn(p);self.assertEqual(c.policy['headline_target'],4)
        p['plays'][0]['words_solved']=7
        p['plays'][1]['words_solved']=3
        c.learn(p)
        self.assertGreater(c.policy['topic_weight']['entertainment'],c.policy['topic_weight']['sports'])
    def test_reported_files_match_checker(self):
        files=list((ROOT/'output').glob('train-*.json'))+list((ROOT/'output').glob('final-*.json'))
        self.assertGreaterEqual(len(files),5)
        for f in files:
            self.assertEqual(check(json.loads(f.read_text())),[],f.name)
    def test_invalid_disconnected_or_wrong_entry_rejected(self):
        p=json.loads((ROOT/'sample_puzzle.json').read_text());p['words'][0]['answer']='WRONG'
        self.assertTrue(check(p))
if __name__=='__main__':unittest.main()
