# SPDX-License-Identifier: CC-BY-SA-3.0
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps
import pypdfium2 as pdfium
from core import Profile, plate, PERCEPTUAL
from stacking import StackOptions, mask_tables, make_base, layout, stack_pdf, MM, combined_curve


def fixture():
    t=np.linspace(0,1,101)
    profiles=[Profile(.035+i*.004+v*t**g,np.tile(255*t[:,None],(1,3)),np.zeros(101))
              for i,(v,g) in enumerate([(.5,2.1),(.7,1.9),(.81,1.8)])]
    img=Image.fromarray(np.tile(np.arange(256,dtype=np.uint8),(95,1))).convert('RGB')
    return profiles,img


class StackTests(unittest.TestCase):
    def test_equivalent_density_axis(self):
        ps,img=fixture()
        original=[p.lut.copy() for p in ps]
        for n in (2,3):
            for knee in (0,70,95):
                for limit in (100,101,125,150,175,199,200):
                    q=combined_curve(ps[:n],limit,knee=knee)
                    self.assertEqual(q.axis[-1],limit)
                    self.assertEqual(q.light[-1],ps[n-1].white)
                    self.assertEqual(q.light[0],ps[0].black)
                    self.assertTrue((np.diff(q.axis)>0).all())
                    self.assertTrue((np.diff(q.light)>=0).all())
                    self.assertTrue((np.diff(q.profile.lut)>=0).all())
                    self.assertTrue((np.diff(q.inks.astype(int),axis=1)>=0).all())
                    self.assertTrue((q.inks[1:,q.axis<=knee]==0).all())
                    self.assertTrue((q.inks[:-1]>=q.inks[1:]).all())
                    self.assertTrue((q.inks[:,-1]==255).all())
                    self.assertEqual(len(q.inks),n)
                    index=make_base(img,q.profile,StackOptions(max_density=limit,knee=knee))
                    self.assertEqual(index.getextrema(),(0,len(q.axis)-1))
                    for j in range(n):
                        ink=q.separate(index,j)
                        self.assertEqual(ink.getextrema(),(0,255))
            a,b=[combined_curve(ps[:n],m) for m in (100,200)]
            self.assertFalse(np.array_equal(a.profile.lut,b.profile.lut))
        for p,lut in zip(ps,original):np.testing.assert_array_equal(p.lut,lut)
        for invalid in (99,201,None,float('nan')):
            with self.assertRaises(ValueError):combined_curve(ps,invalid)

    def test_single_curve_saturation(self):
        ps,_=fixture()
        ps[1].fit[30:]=ps[1].white
        for n in (2,3):
            c=combined_curve(ps[:n],150)
            self.assertTrue(np.isfinite(c.light).all())
            self.assertTrue(np.all(np.diff(c.light)>=0))
            self.assertEqual(c.profile.white,ps[n-1].white)

    def test_single_curve_output(self):
        import re,zlib
        from core import set_lamp
        from proofs import stack_proof,export_proofs
        ps,img=fixture()
        set_lamp(ps[0],60,90,True)
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'orig.png'
            dest=Path(d)/'print.pdf'
            img.save(src)
            for n,limit in ((2,100),(2,150),(3,200)):
                opts=StackOptions(max_density=limit,tones=(8,6),intent=PERCEPTUAL,
                                  mirror=True,sharpen=True,knee=65)
                curve=combined_curve(ps[:n],limit,knee=65)
                index=make_base(img,curve.profile,opts)
                self.assertEqual(stack_pdf([src],dest,ps[:n],opts),n)
                streams=re.findall(rb'/FlateDecode /Length [0-9]+ >>\nstream\n(.*?)\nendstream',dest.read_bytes(),re.S)
                self.assertEqual(len(streams),n)
                for j,stream in enumerate(streams):
                    self.assertEqual(zlib.decompress(stream)[3::4],curve.separate(index,j).tobytes())
                for sim in (False,True):
                    proof=stack_proof(img,ps[:n],opts,simulate=sim)
                    self.assertGreater(sum(proof.getpixel((255,0))),sum(proof.getpixel((0,0))))
                    path=export_proofs([src],d,ps[:n],opts,lambda _:None,True,simulate=sim)[0]
                    with Image.open(path) as saved:np.testing.assert_array_equal(saved,proof)

    def test_local_masks(self):
        ps,img=fixture()
        for count in (2,3):
            tables=mask_tables(ps[:count],StackOptions())
            self.assertEqual(len(tables),count-1)
            for lut in tables:
                self.assertEqual(max(lut[:179]),0)
                self.assertTrue(np.all(np.diff(lut)>=0))
                self.assertEqual(lut[-1],255)
                self.assertTrue(np.all(lut<=np.arange(256)))
            self.assertTrue(np.any(np.array(tables[0])>0))
            if count==3:self.assertTrue(np.all(np.array(tables[1])<=tables[0]))
        self.assertEqual(np.max(mask_tables(ps,StackOptions(strength=0))),0)
        for intent in (0,1):
            opts=StackOptions(intent=intent)
            np.testing.assert_array_equal(make_base(img,ps[0],opts),plate(img,ps[0],False,intent))
            np.testing.assert_array_equal(make_base(img,ps[0],StackOptions(mirror=True,intent=intent)),ImageOps.mirror(make_base(img,ps[0],opts)))

    def test_calibration_order(self):
        ps,_=fixture()
        for bad in [[],ps[:1],ps[::-1],ps+[ps[2]],[ps[0],ps[0]],[None,ps[1]]]:
            with self.assertRaises(ValueError):mask_tables(bad,StackOptions())
        ps[0].set_mix([16,16,25,100])
        with self.assertRaises(ValueError):mask_tables(ps,StackOptions())

    def test_registered_pages(self):
        ps,img=fixture()
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'ramp.png'
            dest=Path(tmp)/'stack.pdf'
            img.save(src,dpi=(40,40))
            for n in [2,3]:
                self.assertEqual(stack_pdf([src,src],dest,ps[:n],StackOptions()),2*n)
                data=dest.read_bytes()
                self.assertEqual(data.count(b'/DeviceCMYK'),2*n)
                self.assertEqual(data.count(b'(20 mm)'),2*n)
                self.assertIn(b'P002',data)
                pdf=pdfium.PdfDocument(dest)
                self.assertEqual(len(pdf),2*n)
                for pg in pdf:
                    np.testing.assert_allclose(pg.get_size(),np.array([297,210])*MM,atol=.01)
                    pg.close()
                pdf.close()
            with self.assertRaises(ValueError):stack_pdf([src],src,ps,StackOptions())
            before=dest.read_bytes()
            with self.assertRaises(FileNotFoundError):stack_pdf([src,'absent.png'],dest,ps,StackOptions())
            self.assertEqual(dest.read_bytes(),before)
            self.assertFalse(list(Path(tmp).glob('*.part')))

    def test_print_dimensions(self):
        size=(210*MM,297*MM)
        sheet,rect=layout(size,'actual')
        np.testing.assert_allclose(rect[2:],size)
        np.testing.assert_allclose(np.array(sheet)/MM,[240,327])
        sheet,rect=layout(size,'A4')
        np.testing.assert_allclose(sheet,size)
        self.assertAlmostEqual(rect[2]/rect[3],210/297)
        self.assertAlmostEqual(rect[0]/MM,15)
