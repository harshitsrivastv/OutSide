import unittest
from outside.render import shirt_or_track,team_color,WHITE,BLUE,Overlay
import numpy as np

class ReplayTests(unittest.TestCase):
    def test_shirt_and_temporary_numbers(self):
        self.assertEqual(shirt_or_track({'label':'20 Mac Allister'},32),'20')
        self.assertEqual(shirt_or_track({'label':'A07'},14),'114')
        self.assertEqual(shirt_or_track({'label':'Messi'},8),'108')
        self.assertEqual(team_color('GK1','K'),WHITE)
        self.assertEqual(team_color('GK2','K'),BLUE)

    def test_hairlines(self):
        tracks=[dict(id=k,team=k,label=k,samples=[[0,x,100,x+55,240,.9]]) for k,x in [('A',150),('B',850)]]
        ov=Overlay(dict(tracks=tracks,meta=dict(fps=30),ball=[],cuts=[],edit_record={}))
        frame=ov.draw(np.zeros((1080,1920,3),np.uint8),0)
        for x,c in [(148,WHITE),(848,BLUE)]:
            self.assertEqual(tuple(frame[174,x]),c)
            self.assertFalse(frame[174,x-1].any() or frame[174,x+1].any())
