import math
import os
from pathlib import Path
import time
import unittest
from research import embodiment_bench as B


class FixtureBody:
    """Independent synthetic fixture; actual Lua peer is checked on the VPS."""
    def step(self, p, goal, action):
        x,z,yaw = p["x"],p["z"],p["yaw"]
        if action in ("left","right"):
            yaw = B.wrap(yaw + (.15 if action == "right" else -.15))
        elif action in ("forward","back"):
            d = .5 if action == "forward" else -.5
            x -= math.sin(yaw)*d
            z += math.cos(yaw)*d
        dx,dz = goal[0]-x,goal[1]-z
        return dict(x=x,z=z,yaw=yaw,distance=math.hypot(dx,dz),
                    bearing=B.wrap(math.atan2(-dx,dz)-yaw))


class BenchTests(unittest.TestCase):
    def test_pose_validation(self):
        self.assertEqual(B.parse_pose("0 0 0 4 0")["distance"],4)
        for s in ("0 0 nan 4 0", "0 0 0 -1 0", "0 0 0 4 9", "0 0"):
            with self.assertRaises(ValueError):
                B.parse_pose(s)

    def test_calibration_and_controls(self):
        body = FixtureBody()
        for s in (1,-1):
            c = B.calibrate(body,s)
            self.assertEqual(c["learned_sign"],s)
            for side in (-1,1):
                self.assertTrue(B.episode(body,side,side,s,c,"adaptive")["reached"])
                self.assertFalse(B.episode(body,side,side,s,c,"idle")["reached"])
                self.assertEqual(B.episode(body,side,side,s,c,"fixed")["reached"],s==1)

    def test_wrong_cue_and_oracle(self):
        body = FixtureBody()
        c = B.calibrate(body,-1)
        self.assertFalse(B.episode(body,1,-1,-1,c,"adaptive")["reached"])
        self.assertTrue(B.episode(body,1,-1,-1,c,"oracle_adaptive")["reached"])

    def test_abstention(self):
        body = FixtureBody()
        c = B.calibrate(body,1)
        c["probes"][0]["after"] = c["probes"][0]["before"]
        self.assertIsNone(B.infer_steering(c["probes"]))
        self.assertEqual(B.choose({"distance":4,"bearing":1},None),"stop")

    @unittest.skipUnless(os.environ.get("NSR_LUANTI_TEST_SOURCE"), "Actual public Luanti peer not selected")
    def test_actual_lua_peer(self):
        source = Path(os.environ["NSR_LUANTI_TEST_SOURCE"]).resolve()
        body = B.Body(source, "lua5.4", time.monotonic()+30)
        for sign in (1,-1):
            c = B.calibrate(body,sign)
            self.assertEqual(c["learned_sign"],sign)
            self.assertTrue(B.episode(body,1,1,sign,c,"adaptive")["reached"])
            self.assertEqual(B.episode(body,1,1,sign,c,"fixed")["reached"],sign==1)

    def test_threshold(self):
        training = [{"intended_side":-1,"receptor_mean":.1},
                    {"intended_side":1,"receptor_mean":.3}]
        t = B.threshold(training)
        self.assertEqual(B.decode(.1,t),-1)
        self.assertEqual(B.decode(.3,t),1)
        training[1]["receptor_mean"] = .05
        with self.assertRaises(ValueError):
            B.threshold(training)


if __name__ == "__main__":
    unittest.main()
