import unittest


class CardTest(unittest.TestCase):
    def test_fe09_face_and_paper(self):
        import numpy as np
        from kurth_card_cv import compose_fe09, native_portrait, paper

        face = native_portrait()
        self.assertEqual(face.shape, (296, 232, 4))
        # The base atlas has transparent holes until the expression is applied.
        for left in (90, 111):
            self.assertTrue(face[112:128, left : left + 16, 3].all())
        self.assertEqual(np.count_nonzero(face[134:158, 100:116, 3]), 368)
        result = np.asarray(compose_fe09())
        background = np.rint(paper()).astype(np.uint8)[:, :, [2, 1, 0, 3]]
        np.testing.assert_array_equal(result[:, :, 3], background[:, :, 3])
        rows, cols = np.nonzero((result != background).any(axis=2))
        self.assertGreater(rows.size, 40000)
        self.assertEqual((rows.min(), rows.max()), (21, 358))
        self.assertGreaterEqual(cols.min(), 20)
        self.assertLess(cols.max(), 272)
