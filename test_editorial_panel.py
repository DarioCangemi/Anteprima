import unittest
from datetime import datetime, timezone, timedelta
from editorial_panel import snapshot,render,render_editor

class PanelTest(unittest.TestCase):
    def test_counts_dates_and_categories(self):
        now=datetime(2027,1,1,1,0,tzinfo=timezone(timedelta(hours=1)))
        a={"title":"Test","section":"cinema","published":now.isoformat(),"own":True}
        b={"title":"Test 2","section":"cinema","published":now.isoformat(),"own":True,"editorial_origin":"fallback"}
        d=snapshot([(now,a),(now.astimezone(timezone.utc)-timedelta(minutes=30),b),(now+timedelta(days=1),a)],now,{"cinema":"Cinema"},lambda a:True,a)
        self.assertEqual((d["today"],d["week"],d["manual"],d["fallback"],d["photo"]),(2,2,1,1,2))
    def test_image_quality_counts(self):
        now=datetime(2027,1,1,12,tzinfo=timezone.utc)
        rows=[(now,{"section":"cinema","image":url}) for url in ("https://example.com/a.jpg","https://example.com/a.jpg?x=1",None)]
        d=snapshot(rows,now,{"cinema":"Cinema"},lambda a:a["image"],None,lambda a:"Foto con crediti")
        self.assertEqual((d["photo"],d["repeat_urls"]),(2,1))
        self.assertEqual(d["image_types"],{"Foto con crediti":2})
    def test_scripts_and_noindex(self):
        now=datetime.now(timezone.utc)
        h=render([],now,{},lambda a:False,{"title":"</script><script>unsafe","published":now.isoformat()})
        self.assertNotIn("</script><script>unsafe",h)
        self.assertIn("noindex,nofollow",h)
        self.assertIn("localStorage",h)
        self.assertIn("solo Dario è attivo",render_editor())
if __name__=="__main__": unittest.main()
