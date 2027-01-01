from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import json
import unittest
import social_desk

class SocialDeskTests(unittest.TestCase):
    def test_only_recent_confirmed_public_rows_unique_and_safe(self):
        now=datetime.now(timezone.utc)
        def row(n,h,title=None,**kwargs):
            return (now-timedelta(hours=h),dict(title=title or n,slug=n,section="cinema",**kwargs))
        rows=[row("first",1,"Titolo </script> & vero",summary="Un dettaglio & utile."),row("first",2),row("paid",3,sponsor="x"),
              row("old",169),row("future",-1),row("long",4,"a"*220)]
        result=social_desk.render(rows,now,{"cinema":"Cinema"},lambda a:"/notizie/"+a["slug"]+".html",lambda a:None,"https://www.anteprimanews.com")
        raw=result.split('<script type="application/json" id="queue-data">',1)[1].split('</script>',1)[0]
        self.assertNotIn("<", raw)
        data=json.loads(raw)
        self.assertEqual(len(data["items"]),2)
        self.assertEqual(data["items"][0]["title"],"Titolo </script> & vero")
        self.assertEqual(len(data["items"][1]["copy"]),180)
        self.assertEqual(data["items"][0]["summary"],"Un dettaglio & utile.")
        self.assertNotIn("paid.html",raw)
        self.assertIn('noindex,nofollow,noarchive',result)
        self.assertIn('twitter.com/intent/tweet',result)
        self.assertIn('Segna pubblicata',result)
if __name__=="__main__": unittest.main()
