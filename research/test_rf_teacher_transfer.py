import unittest
from copy import deepcopy
from research import rf_teacher_transfer as R

class Tests(unittest.TestCase):
    def test_target(self):
        self.assertEqual([R.expected([0,1,1,1],"remove_a",a,b) for a,b in R.INPUTS],[0,1,0,1])
        self.assertEqual([R.expected([0,1,1,1],"disconnect",a,b) for a,b in R.INPUTS],[0]*4)
    def test_selection(self):
        def item(i,w,n,m):return dict(index=i,weights=w,scores={"live":dict(correct=n,minimum_margin_spikes=m)})
        a=item(0,[0,0],3,-1);b=item(1,[2,2],4,.5);c=item(2,[1,1],4,.5)
        self.assertEqual(R.select([a,b,c]),c)
    def test_malformed_panel(self):
        with self.assertRaises(ValueError):R.verify_panel(dict(trials=[],replay=[]),[0,0],R.TRAIN,["live"])
    def test_report(self):
        rows=[dict(arm="live",a=a,b=b,y=int(a or b),spike_counts=[0,0,9 if a or b else 0]) for a,b in R.INPUTS]
        self.assertEqual(R.report(rows,[0,1,1,1])["live"],dict(correct=4,trials=4,minimum_margin_spikes=1.5))
if __name__=="__main__":unittest.main()
