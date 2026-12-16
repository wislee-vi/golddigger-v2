import itertools
import math
import unittest

from quantum_review.math import downside, fidelity, optimize, rbf, statevector, votes

ZERO = (0,) * 5
UP = (.0001,) * 5
DOWN = (-.0001,) * 5


class SyntheticReview(unittest.TestCase):
    def test_overlap(self):
        rows = [ZERO, UP, DOWN, (.002, -.003, 0, .0001, -.0002)]
        for x, y in itertools.product(rows, repeat=2):
            a, b = statevector(x), statevector(y)
            self.assertEqual(len(a), 32)
            self.assertAlmostEqual(math.fsum(t*t for t in a), 1)
            self.assertAlmostEqual(fidelity(x, y), math.fsum(i*j for i,j in zip(a,b))**2)
            self.assertEqual(fidelity(x, y), fidelity(y, x))
            self.assertTrue(0 <= fidelity(x, y) <= 1)
        self.assertAlmostEqual(fidelity(UP, DOWN), 0)

    def test_votes(self):
        rows = [(UP, 0), (DOWN, 1), (ZERO, 2)]
        for kernel, expected in [(fidelity, .496124031), (rbf, .494343638)]:
            p = votes(rows, UP, kernel)
            self.assertAlmostEqual(sum(p), 1)
            self.assertAlmostEqual(p[0], expected)
            self.assertTrue(p[0] > p[2] > p[1])
            self.assertEqual(p, votes(rows, UP, kernel))

    def test_exact(self):
        for scores in itertools.product(range(-2, 3), repeat=3):
            result = optimize(scores)
            self.assertEqual(result['exact'], result['qubo'])
            self.assertGreaterEqual(result['gap'], 0)
        self.assertEqual(optimize([2, 7, -1]),
                         dict(exact=2, qubo=2, local=1, gap=5, masks=16))
        self.assertEqual(optimize([-2, -1])['exact'], 0)
        self.assertEqual(optimize([1]*12)['masks'], 8192)

    def test_stress(self):
        gross = [-9, -3] + [3]*8
        base = downside(gross, 1, 2, .15)
        self.assertAlmostEqual(base['mean_r'], .1)
        self.assertEqual(base['p_loss'], .2)
        self.assertEqual(base['var'], 2)
        self.assertAlmostEqual(base['cvar'], 4)
        self.assertTrue(base['abstain'])
        stress = downside(gross, 2, 2, .15)
        self.assertAlmostEqual(stress['mean_r'], -.4)
        self.assertAlmostEqual(stress['cvar'], 4.5)
        self.assertAlmostEqual(stress['variance'], base['variance'])
        self.assertEqual(downside([0]*10, 0, 2)['cvar'], 0)
        self.assertEqual(downside(gross, 1, 2)['cvar'], 5)
        self.assertTrue(downside([3], 1, 2)['abstain'])
        self.assertFalse(downside([3]*10, 1, 2)['abstain'])

    def test_limits(self):
        for fn, args in [
            (votes, ([(UP, 1)]*129, UP)), (votes, ([(UP, -1)], UP)),
            (fidelity, (UP, ZERO[:4])), (statevector, ([math.nan]*5,)),
            (optimize, ([],)), (optimize, ([1]*13,)), (optimize, ([True],)),
            (downside, ([1]*257, 0, 1)), (downside, ([None], 0, 1)),
            (downside, ([math.inf], 0, 1)), (downside, ([1], -1, 1)),
            (downside, ([1], 0, 0)), (downside, ([1], 0, 1, 0)),
        ]:
            with self.subTest(fn=fn, args=args), self.assertRaises(ValueError):
                fn(*args)
