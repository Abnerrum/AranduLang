import json
import unittest
from web.app import application

class WebTests(unittest.TestCase):
    def call(self,path,method="GET"):
        status=[]
        body=b"".join(application({"PATH_INFO":path,"REQUEST_METHOD":method},lambda s,h:status.append(s)))
        return status[0],body
    def test_home(self):
        self.assertIn(b"Arandu",self.call("/")[1])
    def test_demos(self):
        for endpoint in ("hello","matrix","regression","package"):
            with self.subTest(endpoint=endpoint):
                status,body=self.call("/api/"+endpoint)
                self.assertEqual(status,"200 OK")
                self.assertTrue(json.loads(body)["ok"])
    def test_restrictions(self):
        self.assertEqual(self.call("/api/run","POST")[0],"405 Method Not Allowed")
        self.assertEqual(self.call("/api/run")[0],"404 Not Found")
