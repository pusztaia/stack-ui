"""The QR code of the two-step key: read back by a real decoder where one is installed (zxing-cpp; CI has none),
and always against the code that decoder accepted."""
import hashlib
import unittest

from stack_ui import qr

URI = 'otpauth://totp/Stack%20UI?secret=GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ&issuer=Stack%20UI'
ACCEPTED = 'be8d48c9ec160dec5d8ee0ea0b23604ec785e7c59498215f2aa57cfccdaca0bc'


class QrTest(unittest.TestCase):
    def test_the_code_of_a_key_is_the_accepted_one(self):
        rows = qr.matrix(URI)
        self.assertEqual((len(rows), {len(r) for r in rows}, set(''.join(rows))), (37, {37}, {'0', '1'}))
        self.assertEqual(hashlib.sha256('\n'.join(rows).encode()).hexdigest(), ACCEPTED)

    def test_a_decoder_reads_it_back(self):
        try:
            import zxingcpp
            from PIL import Image
        except ImportError:
            self.skipTest('no QR decoder installed')
        for text in (URI, 'a', 'x' * qr.MAX_BYTES):
            rows = qr.matrix(text)
            side = len(rows) + 8                                   # four modules of white around it
            image = Image.new('L', (side, side), 255)
            for y, row in enumerate(rows):
                for x, dot in enumerate(row):
                    if dot == '1':
                        image.putpixel((x + 4, y + 4), 0)
            found = zxingcpp.read_barcodes(image.resize((side * 8, side * 8), Image.NEAREST))
            self.assertEqual([f.text for f in found], [text])

    def test_too_long_a_text_is_refused(self):
        with self.assertRaises(ValueError):
            qr.matrix('x' * (qr.MAX_BYTES + 1))
