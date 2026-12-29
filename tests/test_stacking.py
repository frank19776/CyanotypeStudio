# SPDX-License-Identifier: CC-BY-SA-3.0
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps
import pypdfium2 as pdfium
from core import Profile, plate, PERCEPTUAL
from stacking import StackOptions, mask_tables, make_base, layout, stack_pdf, MM


def fixture():
    t=np.linspace(0,1,101)
    profiles=[Profile(.035+i*.004+v*t**g,np.tile(255*t[:,None],(1,3)),np.zeros(101))
              for i,(v,g) in enumerate([(.5,2.1),(.7,1.9),(.81,1.8)])]
    img=Image.fromarray(np.tile(np.arange(256,dtype=np.uint8),(95,1))).convert('RGB')
    return profiles,img


class StackTests(unittest.TestCase):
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
