# SPDX-License-Identifier: CC-BY-SA-3.0
from pathlib import Path
import tempfile
import unittest
import numpy as np
from PIL import Image
import pypdfium2 as pdfium
from core import export,softproof,adjust_tones,RELATIVE
from paper import Paper,MM,pair_pdf
from proofs import export_proofs,stack_proof
from stacking import stack_pdf,StackOptions
from test_stacking import fixture


class OutputTests(unittest.TestCase):
    def test_dimensions(self):
        size=200*MM,100*MM
        for mode,v in [('width',120),('height',60),('percent',60)]:
            plan=Paper(mode=mode,value=v).plan(size)
            np.testing.assert_allclose(plan.image,(120,60))
            np.testing.assert_allclose(plan.sheet,(120,60))
        with self.assertRaises(ValueError):Paper('A4',mode='width',value=400).plan(size)
        with self.assertRaises(ValueError):Paper('driver',sheet=(216,279),pairing='pair').plan(size)
        with self.assertRaises(ValueError):Paper('A4',mode='fit',margin=110).plan(size)

    def test_asymmetric_feed(self):
        size=210*MM,148*MM
        for wh in [(210,297),(297,210)]:
            p=Paper('driver',wh,(2.96,13.97,2.96,2.96),'fit',pairing='pair')
            plan=p.plan(size,True)
            self.assertEqual(len(plan.origins),2)
            for ox,oy in plan.origins:
                x,y,w,h=plan.frame
                self.assertGreaterEqual(ox+x+6.5,2.96)
                self.assertGreaterEqual(oy+y+6.5,13.97)
                self.assertLessEqual(ox+x+w-6.5,wh[0]-2.96)
                self.assertLessEqual(oy+y+h-6.5,wh[1]-2.96)
            self.assertAlmostEqual(plan.image[0]/plan.image[1],210/148)

    def test_two_up(self):
        ps,im=fixture()
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            src=d/'source.png'
            im.save(src,dpi=(80,80))
            dest=d/'sheets.pdf'
            paper=Paper('A4',mode='fit',pairing='pair')
            for n in (2,3):
                count=stack_pdf([src],dest,ps[:n],StackOptions(output=paper))
                self.assertEqual(count,n-1)
                doc=pdfium.PdfDocument(dest)
                self.assertEqual(len(doc),n-1)
                for page in doc:
                    np.testing.assert_allclose(page.get_size(),np.array([210,297])*MM,atol=.01)
                    page.close()
                doc.close()
                self.assertEqual(dest.read_bytes().count(b'/DeviceCMYK'),n)
                self.assertEqual(dest.read_bytes().count(b'(20 mm)'),n)
            pair_pdf([src,src,src],dest,ps[0],300,False,RELATIVE,(0,0),paper,lambda _:None)
            self.assertEqual(dest.read_bytes().count(b'/Type /Page '),2)
            self.assertEqual(dest.read_bytes().count(b'/DeviceCMYK'),3)
            pair_pdf([src],dest,ps[0],300,False,RELATIVE,(0,0),Paper('A4',mode='fit',pairing='repeat'),lambda _:None)
            self.assertEqual(dest.read_bytes().count(b'/DeviceCMYK'),2)
            self.assertEqual(dest.read_bytes().count(b'/Type /Page '),1)

    def test_proof_and_tiff(self):
        ps,im=fixture()
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'in.tif'
            im.save(path,save_all=True,append_images=[im],dpi=(150,150))
            args=StackOptions(mirror=True,tones=(6,-7))
            paths=export_proofs([path],d,[ps[0]],args,lambda _:None)
            self.assertEqual(len(paths),2)
            expected=softproof(adjust_tones(im,6,-7),ps[0],False)
            with Image.open(paths[0]) as out:
                self.assertEqual(out.mode,'RGB')
                self.assertIn('icc_profile',out.info)
                np.testing.assert_array_equal(out,expected)
            self.assertNotEqual(export_proofs([path],d,[ps[0]],args,lambda _:None)[0],paths[0])
            paths=export_proofs([path],d,ps,StackOptions(),lambda _:None,True)
            with Image.open(paths[1]) as out:
                np.testing.assert_array_equal(out,stack_proof(im,ps,StackOptions()))
                self.assertGreater(sum(out.getpixel((255,0))),sum(out.getpixel((0,0))))
            tiffs=export(path,d,ps[0],300,False,'.tif',lambda _:None,paper=Paper(mode='width',value=123))
            with Image.open(tiffs[0]) as out:self.assertAlmostEqual(out.width*25.4/out.info['dpi'][0],123,places=2)

    def test_stack_uses_tones_once(self):
        from stacking import make_base
        from core import plate
        ps,im=fixture()
        opts=StackOptions(tones=(15,12))
        corrected=adjust_tones(im,15,12)
        np.testing.assert_array_equal(make_base(im,ps[0],opts),plate(corrected,ps[0],False))
        np.testing.assert_array_equal(stack_proof(im,ps,opts),stack_proof(corrected,ps,StackOptions()))
        self.assertNotEqual(stack_proof(im,ps,opts).tobytes(),stack_proof(im,ps,StackOptions()).tobytes())
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'ramp.png'
            im.save(src)
            out=export_proofs([src],tmp,ps,opts,lambda _:None,True)[0]
            with Image.open(out) as png:np.testing.assert_array_equal(png,stack_proof(im,ps,opts))

    def test_single_lamp_on_stack(self):
        from stacking import make_base
        from core import set_lamp
        ps,im=fixture()
        opts=StackOptions(tones=(5,-8),mirror=True)
        uniform=stack_proof(im,ps,opts)
        raw=make_base(im,ps[0],opts)
        set_lamp(ps[0],0,90,True)
        uncorrected=stack_proof(im,ps,opts,simulate=True)
        set_lamp(ps[0],70,90,True)
        lit=stack_proof(im,ps,opts,simulate=True)
        self.assertNotEqual(raw.tobytes(),make_base(im,ps[0],opts).tobytes())
        self.assertNotEqual(uncorrected.tobytes(),lit.tobytes())
        np.testing.assert_array_equal(uniform,stack_proof(im,ps,opts))
        self.assertGreater(sum(lit.getpixel((255,0))),sum(lit.getpixel((0,0))))
        self.assertEqual([p.strength for p in ps],[70,0,0])
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'lamp.png'
            im.save(src)
            out=export_proofs([src],tmp,ps,opts,lambda _:None,True,False,True)[0]
            with Image.open(out) as png:np.testing.assert_array_equal(png,lit)
            dest=Path(tmp)/'lamp.pdf'
            self.assertEqual(stack_pdf([src],dest,ps,opts),3)
            import zlib,re
            data=dest.read_bytes()
            streams=re.findall(rb'/FlateDecode /Length [0-9]+ >>\nstream\n(.*?)\nendstream',data,re.S)
            self.assertEqual(len(streams),3)
            k=np.frombuffer(zlib.decompress(streams[0]),dtype=np.uint8)[3::4]
            np.testing.assert_array_equal(k,np.asarray(make_base(im,ps[0],opts)).ravel())
            from stacking import mask_tables
            for stream,table in zip(streams[1:],mask_tables(ps,opts)):
                ink=np.frombuffer(zlib.decompress(stream),dtype=np.uint8)[3::4]
                np.testing.assert_array_equal(ink,np.asarray(table)[k])
