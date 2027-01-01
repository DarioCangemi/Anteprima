import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from unittest.mock import patch, Mock
from datetime import datetime
import editorial_desk as d
import sys,types
sys.modules.setdefault("anthropic",types.ModuleType("anthropic"))
sys.modules.setdefault("feedparser",types.ModuleType("feedparser"))
import update
from PIL import Image

def event(title="Titolo di prova"):
    return {"action":"opened","issue":{"number":72,"user":{"login":d.OWNER},"title":d.PREFIX+title,
          "created_at":"2026-12-28T15:15:00Z","updated_at":"2026-12-28T15:15:00Z",
          "body":"""### Sezione

Cinema

### Sommario

Un sommario del testo scritto dall'autore.

### Firma

Dario Cangemi

### Argomenti

Cinema italiano, Distribuzione

### Foto

_No response_

### Crediti foto

_No response_

### Conferma di pubblicazione

- [x] Confermo di voler pubblicare.

### Testo

Primo paragrafo scritto da me.

### Un titolo nel corpo

Secondo paragrafo: testo autentico e completo."""}}

class DeskTests(unittest.TestCase):
    def test_owner_publish_and_edit_stable_identity(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/"redazione"
            e=event()
            a=d.write_issue(e,d.OWNER,d.REPO,path)
            self.assertIn("### Un titolo nel corpo",a["body"])
            self.assertEqual(a["source"],"Dario Cangemi")
            self.assertEqual(a["date"],"2026-12-28T15:15:00+00:00")
            self.assertEqual(d.read_articles(path)[0],a)
            e["action"]="edited";e["issue"]["title"]=d.PREFIX+"Titolo corretto"
            e["issue"]["updated_at"]="2026-12-29T11:00:00Z"
            b=d.write_issue(e,d.OWNER,d.REPO,path)
            self.assertEqual(a["id"],b["id"]);self.assertEqual(a["slug"],b["slug"])
            self.assertEqual(a["date"],b["date"]);self.assertNotEqual(a["modified"],b["modified"])
    def test_owner_only_and_confirmation(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/"redazione"
            with self.assertRaises(PermissionError): d.write_issue(event(),"someone",d.REPO,path)
            e=event();e["issue"]["user"]["login"]="someone"
            with self.assertRaises(PermissionError): d.write_issue(e,d.OWNER,d.REPO,path)
            e=event();e["issue"]["body"]=e["issue"]["body"].replace("- [x]","- [ ]")
            with self.assertRaises(ValueError):d.write_issue(e,d.OWNER,d.REPO,path)
            self.assertFalse(path.exists())
    def test_photo_requires_real_file_and_credit(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)/"redazione"; photos=Path(temp)/"foto";photos.mkdir()
            e=event();e["issue"]["body"]=e["issue"]["body"].replace("### Foto\n\n_No response_", "### Foto\n\nfilm.webp")
            with self.assertRaises(ValueError):d.write_issue(e,d.OWNER,d.REPO,root,photos)
            Image.new("RGB",(600,400)).save(photos/"film.webp")
            with self.assertRaises(ValueError):d.write_issue(e,d.OWNER,d.REPO,root,photos)
            e["issue"]["body"]=e["issue"]["body"].replace("### Crediti foto\n\n_No response_","### Crediti foto\n\nDario Cangemi, foto propria")
            self.assertEqual(d.write_issue(e,d.OWNER,d.REPO,root,photos)["photo_credit"],"Dario Cangemi, foto propria")
    def test_explicit_redactor_allowlist(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/"redazione"
            e=event();e["issue"]["user"]["login"]="redattore-test"
            with patch.dict(os.environ,{"ANTEPRIMA_PUBLISHERS":""}):
                with self.assertRaises(PermissionError):
                    d.write_issue(e,"redattore-test",d.REPO,path)
            with patch.dict(os.environ,{"ANTEPRIMA_PUBLISHERS":'["redattore-test"]'}):
                with self.assertRaises(PermissionError):
                    d.write_issue(e,"altro",d.REPO,path)
                self.assertEqual(d.write_issue(e,"redattore-test",d.REPO,path)["manual_issue"],72)
            with patch.dict(os.environ,{"ANTEPRIMA_PUBLISHERS":'{"redattore-test":true}'}):
                self.assertEqual(d.allowed_publishers(),{d.OWNER.casefold()})
    def test_attachment_validated_reencoded_and_imported(self):
        import io
        url="https://github.com/user-attachments/assets/12345678-1234-1234-1234-123456789abc"
        self.assertEqual(d.attachment_url("![foto]("+url+")"),url)
        self.assertIsNone(d.attachment_url("https://example.com/image.jpg"))
        self.assertFalse(d.approved_asset_url("https://github.com@evil.example/user-attachments/assets/x"))
        self.assertFalse(d.approved_asset_url("http://objects.githubusercontent.com/x"))
        with TemporaryDirectory() as temp:
            root=Path(temp)/"redazione"; photos=Path(temp)/"foto"
            e=event();e["issue"]["body"]=e["issue"]["body"].replace("### Foto\n\n_No response_", "### Foto\n\n![foto]("+url+")").replace("### Crediti foto\n\n_No response_", "### Crediti foto\n\nFotografo autorizzato")
            out=io.BytesIO();Image.new("RGB",(1200,675),"blue").save(out,format="PNG")
            with patch.object(d,"build_opener") as opener:
                response=opener.return_value.open.return_value.__enter__.return_value
                response.geturl.return_value=url;response.read.return_value=out.getvalue()
                item=d.write_issue(e,d.OWNER,d.REPO,root,photos)
                self.assertTrue((photos/item["photo"]).is_file())
                with Image.open(photos/item["photo"]) as image: self.assertEqual(image.format,"JPEG")
            self.assertEqual(item["photo_credit"],"Fotografo autorizzato")
    def test_fresh_homepage_repeats_before_old(self):
        now=datetime(2026,12,28,21,tzinfo=update.ROME)
        new={"id":"new","section":"industria","title":"Notizia nuova","published":"2026-12-28T19:00:00+01:00"}
        old={"id":"old","section":"industria","title":"Notizia vecchia","published":"2026-11-21T19:00:00+01:00"}
        self.assertEqual(update.fresh_section_items([new,old],"industria",{"new"},now),[new])
    def test_homepage_never_falls_back_to_old_news_or_repackaged_source(self):
        now=datetime(2026,12,29,8,tzinfo=update.ROME)
        new={"id":"new","section":"cinema","title":"Notizia nuova","published":"2026-12-29T07:00:00+01:00","priority":2}
        yesterday={**new,"id":"yesterday","published":"2026-12-28T07:00:00+01:00","priority":5}
        stale={**new,"id":"stale","section":"industria","published":"2026-12-26T19:00:00+01:00","priority":5}
        recycled={**new,"id":"recycled","source_published":"2026-12-25T19:00:00+01:00"}
        vision={**new,"id":"vision","section":"visioni","own":True}
        self.assertEqual(update.home_news([new,yesterday,stale,recycled,vision],now),[new,yesterday])
        self.assertEqual(update.home_lead([new,yesterday],now),new)
        self.assertEqual(update.fresh_section_items([stale],"industria",set(),now),[])
        self.assertEqual(update.fresh_section_items([new,yesterday],"cinema",{"new"},now),[yesterday])

    def test_candidate_selection_prefers_missing_desks_and_filters_duplicates(self):
        def row(i,title,source,foreign=True):
            return {"id":str(i),"title":title,"source":source,"foreign":foreign,"published":f"2026-12-29T06:{i:02d}:00+00:00"}
        cinema=[row(i,f"Nuova opera numero {i}","Deadline") for i in range(10,30)]
        industry=row(1,"Box office Italia: incassi di dicembre","Box Office Biz",False)
        tv=row(2,"Una serie Netflix debutta in gennaio","TVLine")
        news=row(3,"Festival di Sanremo: il programma","ANSA Cultura e Spettacoli",False)
        selected=update.select_candidates(cinema+[industry,tv,news,news],{"cinema":10})
        ids=[a["id"] for a in selected]
        self.assertTrue({"1","2","3"}<=set(ids))
        self.assertEqual(len(ids),len(set(ids)))
        self.assertLessEqual(len(ids),update.MAX_NEW_PER_RUN)

    def test_reconcile_owner_only_and_stale_event(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)
            a=event()["issue"]; b=event("Non autorizzato")["issue"]; b["number"]=99;b["user"]={"login":"altro"}
            self.assertEqual(d.reconcile([a,b],path),1)
            self.assertEqual(len(d.read_articles(path)),1)
            e=event("Nuova versione");e["action"]="edited";e["issue"]["updated_at"]="2026-12-29T11:00:00Z"
            d.write_issue(e,d.OWNER,d.REPO,path)
            d.reconcile([a],path)
            self.assertEqual(d.read_articles(path)[0]["title"],"Nuova versione")
    def test_auto_archive_review_with_source_and_cap(self):
        a={"id":"flagged","title":"Titolo di cinema","section":"cinema","summary":"Sommario informativo e distinto dalla prima frase.","body":"Nel materiale non sono indicati altri dettagli.","source":"ANSA","url":"https://ansa.it/notizia","published":"2026-12-27T15:00:00+00:00","slug":"intatto"}
        own={**a,"id":"own","own":True}
        body=("Il film arriva in sala il 31 gennaio. La distribuzione ha annunciato una nuova data per le proiezioni. "
              "Il lungometraggio racconta la vicenda di un insegnante. La presentazione del cast si terrà a Roma. "
              "Il regista ha lavorato alla sceneggiatura con la produttrice e ha girato le scene a Torino. "
              "La produzione è iniziata a marzo e le riprese si sono concluse nel mese di settembre.")
        result={"title":"Il film arriva nelle sale","summary":"Le proiezioni iniziano a gennaio dopo le riprese a Torino.","body":body}
        data={"articles":[a,own]}
        now=datetime(2026,12,28,21,tzinfo=update.ROME)
        with patch.object(update,"fetch_fulltext",return_value="Testo della fonte "*60),patch.object(update,"review",return_value=result) as rev:
            self.assertEqual(update.audit_archive(Mock(),data,now),1)
            self.assertEqual(a["published"],"2026-12-27T15:00:00+00:00")
            self.assertEqual(a["slug"],"intatto")
            self.assertEqual(own["body"],"Nel materiale non sono indicati altri dettagli.")
            self.assertEqual(update.audit_archive(Mock(),data,now),0)
            rev.assert_called_once()
        data["editorial_audit"]["attempts"]=3
        with patch.object(update,"fetch_fulltext") as fetch:
            self.assertEqual(update.audit_archive(Mock(),data,now),0);fetch.assert_not_called()
    def test_archive_unavailable_source_costs_no_model(self):
        a={"id":"x","title":"Titolo","summary":"Sommario informativo","body":"Nel materiale non sono indicati altri dettagli.","url":"https://example.com","source":"ANSA","published":"2026-12-28T15:00:00+00:00"}
        with patch.object(update,"fetch_fulltext",return_value=""),patch.object(update,"review") as rev:
            self.assertEqual(update.audit_archive(Mock(),{"articles":[a]},datetime(2026,12,28,21,tzinfo=update.ROME)),0)
            rev.assert_not_called()
    def test_manual_bypasses_rewriter_and_preserves_issue_time(self):
        with TemporaryDirectory() as temp:
            a=d.write_issue(event(),d.OWNER,d.REPO,Path(temp))
            with patch.object(update.editorial_desk,"read_articles",return_value=[a]),patch.object(update,"OWN_FILE","no-file"):
                data={"articles":[]}
                update.sync_own(data)
                self.assertEqual(data["articles"][0]["published"],"2026-12-28T15:15:00+00:00")
                self.assertIn("Primo paragrafo",data["articles"][0]["body"])
if __name__=="__main__":
    unittest.main()
