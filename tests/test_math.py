"""Offline regression checks. No API keys, model downloads or football video required."""
import gzip,json,unittest
from pathlib import Path
import numpy as np
from outside.analytics import action,bypass,ppda,shape,tm,xy
from outside.calibrate import solve,landmarks,project
from outside.review import apply
from outside.worker import timeline

ROOT=Path(__file__).resolve().parents[1]
FOUR_FOUR_TWO=[(x,y) for x in (18,32) for y in (4,22,46,64)]+[(56,22),(56,46)]

class Math(unittest.TestCase):
    def test_clock(self):
        def second(period,stamp):return tm(dict(period=period,timestamp=stamp))
        self.assertEqual(second(1,'00:46:03.824'),2763.824)
        self.assertEqual(second(2,'00:01:03.824'),2763.824)
        self.assertEqual(second(3,'00:00:00.000'),5400)
        self.assertEqual(second(4,'00:00:01.200'),6301.2)

    def test_scale_and_direction(self):
        self.assertEqual(xy([120,80]),(105,68))
        self.assertEqual(xy([0,0],True),(105,68))
        self.assertEqual(xy([60,40],True),(52.5,34))
        self.assertEqual(xy(None),(None,None))

    def test_bands_and_area(self):
        s=shape(FOUR_FOUR_TWO[::-1])
        self.assertEqual(s,dict(seen=10,back_m=18,back_mid_m=14,mid_front_m=24,
                                width_m=60,length_m=38,envelope_m2=2280,bands='4-4-2'))
        self.assertIsNone(shape(FOUR_FOUR_TWO[:6]))
        self.assertIsNone(shape([(10+i*.1,i*5) for i in range(10)]))

    def test_forward_only_and_wide_exclusion(self):
        self.assertEqual(bypass((20,34),(100,34),FOUR_FOUR_TWO),3)
        self.assertEqual(bypass((20,34),(49.5,34),FOUR_FOUR_TWO),0)
        self.assertEqual(bypass((20,2),(100,2),FOUR_FOUR_TWO),0)
        self.assertEqual(bypass((100,2),(20,2),FOUR_FOUR_TWO),0)
        self.assertIsNone(bypass((20,34),(100,34),FOUR_FOUR_TWO[:6]))

    def test_pressure_threshold_and_missing_denominator(self):
        row=lambda team,x: dict(team=team,x_m=x)
        ps=[row('B',63),row('B',22),row('B',63.01),row('A',23)]
        self.assertEqual(ppda('A',ps,[row('A',41.99),row('B',42)]),(2,0,None))
        self.assertEqual(ppda('A',ps,[row('A',42)]),(2,1,2.))
        self.assertTrue(action({'type':{'name':'Duel'},'duel':{'type':{'name':'Tackle'}}}))
        self.assertFalse(action({'type':{'name':'Foul Committed'},'foul_committed':{'offensive':True}}))
        self.assertFalse(action({'type':{'name':'Pressure'}}))

    def test_camera_recovers_known_projection_with_outlier(self):
        field=landmarks()
        image=field*[13,11]+[140,143]
        pts=np.c_[image,np.ones(len(field))]
        pts[8,:2]=[1660,720]
        H,hull,err,count=solve(pts,1920,1080)
        self.assertEqual(count,31)
        self.assertLess(err,.01)
        np.testing.assert_allclose(project(H,image),field,atol=.001)
        pts[4:,2]=.08
        self.assertIsNone(solve(pts,1920,1080))

    def test_tracking_cuts_and_long_gaps(self):
        t=dict(meta=dict(fps=30,width=1920),manual_ball_frames=[3],cuts=[4],
               tracks=[dict(id='A',team='A',label='A',samples=[[i,1,2,3,4,.8] for i in [0,3,6,25]])],
               ball=[[i,i*5,2,.7] for i in [0,3,6,25]])
        frames,ball,_=timeline(t)
        self.assertEqual(ball[2][:2],[10,2])
        self.assertEqual(ball[3][-1],'review')
        self.assertEqual(ball[2][-1],'interpolation')
        self.assertEqual(set(frames),{0,1,2,3,6,25})
        self.assertEqual(set(ball),set(frames))

    def test_review_coverage_and_identity(self):
        with gzip.open(ROOT/'examples/final-tracks.json.gz') as f:cache=json.load(f)
        review=json.loads((ROOT/'examples/final-review.json').read_text())
        frames,ball,tracks=timeline(apply(cache['raw'],review))
        self.assertEqual(cache['raw']['meta']['frames'],1200)
        self.assertEqual(len(frames),1089)
        self.assertEqual([sum(v[-1]==k for v in ball.values()) for k in ('model','review','interpolation')],[280,46,454])
        self.assertEqual(next(t['label'] for t in tracks if t['track']=='A32'),'20 Mac Allister')
        for samples in frames.values():
            ids=[s[0] for s in samples]
            self.assertEqual(len(ids),len(set(ids)))
