import unittest, tempfile
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageOps
from mixed import single_four,combine_a5,U
from core import Profile,load_profile

class A5Test(unittest.TestCase):
    def test_add_separate_cmyk(self):
        image=Image.new('RGB',(1260,888),(14,42,70))
        pen=ImageDraw.Draw(image)
        for i,(x,y) in enumerate(U):
            level=int((20-i%21)*[4,5,7,9][i//21])
            pen.rectangle(((x-3)*6,(y-9)*6,(x+3)*6,(y+9)*6),fill=(14+level,42+level,70+level))
        raw=np.linspace(.025,.88,101)
        k=Profile(raw,np.repeat((raw*255)[:,None],3,axis=1),np.zeros(101),strength=25,radial=True,edits={'main':{'44':None}})
        for im in (image,ImageOps.mirror(image),image.transpose(Image.Transpose.ROTATE_90)):
            chart,xy=single_four(im)
            self.assertEqual(xy.shape,(84,2))
            p=combine_a5(k,chart,'a5.tif')
            self.assertTrue(np.all(np.diff(p.channels[:,-1])>0))
            self.assertIsNone(k.channels)
            np.testing.assert_equal(p.raw,k.raw)
            self.assertEqual(p.edits,k.edits)
            self.assertEqual(p.strength,k.strength)
            p.set_mix(p.recommend())
            self.assertEqual(p.color(Image.new('L',(1,1),255)).mode,'CMYK')
            with tempfile.TemporaryDirectory() as td:
                path=Path(td)/'profile.json'
                p.save(path)
                saved=load_profile(path)
                self.assertEqual(saved.cmyk_source,'a5.tif')
                self.assertEqual(saved.recipe,p.recipe)
        self.assertIsNone(single_four(Image.new('RGB',image.size,'white')))

    def test_cropped_bottom_and_stronger_yellow(self):
        image=Image.new('RGB',(704,453),(18,56,96))
        pen=ImageDraw.Draw(image)
        for i in range(84):
            r,j=divmod(i,21)
            x=89+29.3*j
            y=118+94*r
            v=int((20-j)*[2,4,8,5][r])
            pen.rectangle((x-13,y-38,x+13,y+38),fill=(18+v,56+v,96+v))
        profile,xy=single_four(image)
        np.testing.assert_allclose(xy[::21,1],[118,212,306,400],atol=6)
        self.assertGreater(profile.channels[2,-1],profile.channels[3,-1])
        self.assertTrue(xy[0,0]<xy[20,0])
