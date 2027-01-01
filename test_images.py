import os
import sys
import types
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch
from tempfile import TemporaryDirectory
import json
from datetime import datetime, timezone
sys.modules.setdefault("anthropic",types.ModuleType("anthropic"))
sys.modules.setdefault("feedparser",types.ModuleType("feedparser"))
import update
import image_registry as ir

class ImagesTests(TestCase):
    def test_strict_licence(self):
        for bad in ["CC BY-NC 4.0","CC BY-ND 2.0","CC BY-SA-NC 3.0","CC BY 4.0 extra"]:
            self.assertIsNone(ir.LICENSE.fullmatch(bad))
        for good in ["CC BY 4.0","CC BY-SA 3.0","CC0 1.0"]:
            self.assertIsNotNone(ir.LICENSE.fullmatch(good))
    def test_wrong_domain(self):
        self.assertFalse(ir.safe_host("https://upload.wikimedia.org.example.com/a",{"upload.wikimedia.org"}))
        self.assertFalse(ir.safe_host("http://upload.wikimedia.org/a",{"upload.wikimedia.org"}))
    def test_no_fake_poster_or_placeholder(self):
        a={"title":"Film","section":"cinema","summary":"Sommario","published":"2026-12-28T15:00:00+00:00","slug":"film","id":"id","url":"https://example.com/film","body":"Testo", "poster":"https://static.tvmaze.com/test.jpg"}
        self.assertNotIn("<img", update.card_html(a))
        self.assertNotIn("tc-main", update.card_html(a))
        self.assertIsNone(update.editorial_image(a))
    def test_metadata(self):
        meta={"LicenseShortName":{"value":"CC BY-SA 4.0"},"Artist":{"value":"Autore di prova"},"LicenseUrl":{"value":"https://creativecommons.org/licenses/by-sa/4.0/"}}
        resource={"query":{"pages":[{"title":"File:portrait.jpg","imageinfo":[{"descriptionurl":"https://commons.wikimedia.org/wiki/File:portrait.jpg","thumburl":"https://upload.wikimedia.org/a.jpg","mime":"image/jpeg","width":1500,"height":1200,"extmetadata":meta}]}]}}
        with patch.object(ir,"query",return_value=resource):
            self.assertEqual(ir.photo_info("portrait.jpg","Nome")["author"],"Autore di prova")
            meta["LicenseShortName"]={"value":"CC BY-NC 4.0"}
            self.assertIsNone(ir.photo_info("portrait.jpg","Nome"))
    def test_curated_lookup_and_retry(self):
        a={"title":"Luca Guadagnino al cinema", "tags":["Nome estraneo","Luca Guadagnino"],"published":"2026-12-28","section":"cinema"}
        data={"articles":[a]}
        with patch.object(ir,"photo_info",return_value=None) as fetch, patch.object(ir,"exact_portrait") as exact:
            ir.enrich(data,now=datetime(2026,12,28,tzinfo=timezone.utc),log=lambda *x:None)
            self.assertEqual(fetch.call_count,1)
            exact.assert_not_called()
            ir.enrich(data,now=datetime(2026,12,29,tzinfo=timezone.utc),log=lambda *x:None)
            self.assertEqual(fetch.call_count,1)
    def test_manual_without_photo_and_queue_receive_verified_cached_assets(self):
        a={"own":True,"title":"Robert Eggers presenta Werwulf","tags":["Robert Eggers"],"published":"2026-12-30"}
        q={"title":"Robert Eggers annuncia un progetto","tags":["Robert Eggers"],"published":"2026-12-30"}
        old={"title":"Robert Eggers torna al cinema","tags":[],"published":"2025-01-01"}
        asset={"path":"verified"}
        d={"articles":[a,old],"publication_queue":[q],"image_registry_v2":{"robert eggers":{"asset":asset,"catalog_file":None}}}
        with patch.object(ir,"valid",side_effect=lambda x: bool(x and x.get("path")=="verified")):
            ir.enrich(d,limit=0,log=lambda *x:None)
        self.assertEqual(a["news_image"],asset)
        self.assertEqual(q["news_image"],asset)
        self.assertEqual(old["news_image"],asset)
    def test_headline_subject_replaces_secondary_portrait_only_when_verified(self):
        old={"path":"old","file":"File:secondary.jpg","subject":"Swizz Beatz"}
        new={"path":"new","file":"File:Alicia Keys Way Out West 2013.jpg","subject":"Alicia Keys al festival Way Out West di Göteborg, 2013"}
        row={"title":"Alicia Keys conduce i Grammy","tags":["Alicia Keys","Swizz Beatz"],"summary":"Alicia Keys e Swizz Beatz","published":"2027-01-01","news_image":old}
        d={"articles":[row],"image_registry_v2":{"alicia keys":{"asset":new,"catalog_file":"Alicia Keys Way Out West 2013.jpg"}}}
        with patch.object(ir,"valid",side_effect=lambda x: bool(x and x.get("path") in {"old","new"})):
            ir.enrich(d,limit=0,log=lambda *x:None)
            self.assertEqual(row["news_image"],new)
            ir.enrich(d,limit=0,log=lambda *x:None)
            self.assertEqual(row["news_image"],new)
            row["news_image"]=old
            d["image_registry_v2"]={}
            ir.enrich(d,limit=0,log=lambda *x:None)
            self.assertEqual(row["news_image"],old)

    def test_sorrento_and_fund_context_specific(self):
        self.assertEqual(list(ir.context_keys({"title":"Capodanno al Teatro Tasso con tre film in corsa per gli Oscar","section":"cinema"})),["tassosorrento"])
        self.assertEqual(list(ir.context_keys({"title":"Fondo cinema, firmato il riparto dei 50 milioni: nulla ai selettivi","section":"industria"})),["mic"])
        self.assertNotIn("tassosorrento",list(ir.context_keys({"title":"Sorrento, dal 1° al 6 gennaio il Film & Food Festival al Teatro Tasso","section":"cinema"})))
        self.assertNotIn("mic",list(ir.context_keys({"title":"Fondo cinema, firmato il riparto dei 50 milioni","section":"tv"})))
        self.assertNotIn("mic",list(ir.context_keys({"title":"Fondo cinema, stanziati 10 milioni","section":"industria"})))

    def test_precise_context_beats_generic_subject(self):
        self.assertEqual(list(ir.context_keys({"title":"Concerto di Capodanno di Vienna 2027","section":"attualita"})),["musikverein"])
        self.assertEqual(list(ir.context_keys({"title":"A24 compra il Los Feliz 3","section":"industria"})),["losfeliz"])
        self.assertEqual(list(ir.context_keys({"title":"Netflix chiude il 2026 in Borsa","section":"industria"})),["netflixhq"])
        self.assertEqual(list(ir.context_keys({"title":"Una serie Netflix debutta","section":"tv"})),["tv"])

    def test_no_unrelated_festival_fallback(self):
        self.assertEqual(list(ir.context_keys({"title":"Il San Carlo apre la stagione lirica","section":"attualita"})),["sancarlo"])
        self.assertEqual(list(ir.context_keys({"title":"Premio Paganini: nuove candidature","section":"attualita"})),["paganini"])
        self.assertEqual(list(ir.context_keys({"title":"Broadway, dati del botteghino","section":"industria"})),["broadway"])
        self.assertEqual(list(ir.context_keys({"title":"Nuova stagione lirica","section":"attualita"})),[])
        self.assertIn("tv",list(ir.context_keys({"title":"Rai presenta il nuovo palinsesto","section":"attualita"})))
    def test_manual_sync_preserves_verified_visual(self):
        a={"id":"x","title":"Notizia","tags":["Robert Eggers"],"own":True,"date":"","photo":None}
        prev={**a,"published":"2026-12-30T12:00:00+00:00","news_image":{"path":"verified"}}
        d={"articles":[prev]}
        with patch.object(update,"read_own",return_value=[a.copy()]),patch.object(ir,"valid",side_effect=lambda x: bool(x and x.get("path")=="verified")):
            update.sync_own(d)
        self.assertEqual(d["articles"][0]["news_image"],prev["news_image"])

    def test_credit_and_own_photo(self):
        own={"photo":"visioni-una-porta.webp","title":"Una porta","section":"visioni"}
        self.assertIn("Illustrazione originale",update.image_credit(own,True))
        self.assertIn("/foto/notizie/crop-",update.cover(own))
        self.assertIn("photo-landscape",update.cover(own))
    def test_archive_uses_cache_beyond_90(self):
        older={"title":"Luca Guadagnino al cinema","tags":["Luca Guadagnino"],"published":"2025-01-01","section":"cinema"}
        data={"articles":[{"title":"Titolo","published":"2026-01-01","tags":[]} for _ in range(100)]+[older]}
        with patch.object(ir,"photo_info",return_value={"from":"commons"}) as fetch, patch.object(ir,"localize",return_value={"path":"fake","file":"File:portrait.jpg"}), patch.object(ir,"valid",side_effect=lambda x: isinstance(x,dict) and x.get("path")=="fake"):
            ir.enrich(data,limit=9,now=datetime(2026,12,28,tzinfo=timezone.utc),log=lambda *x:None)
            self.assertEqual(fetch.call_count,1)
            self.assertEqual(older["news_image"]["path"],"fake")
    def test_archive_network_budget(self):
        arts=[{"title":"Persona "+str(i),"tags":["Persona "+str(i)],"published":f"2026-01-{i%28+1:02d}","section":"cinema"} for i in range(150)]
        with patch.object(ir,"exact_portrait",return_value=None) as fetch:
            data={"articles":arts}
            ir.enrich(data,limit=9,now=datetime(2026,12,28,tzinfo=timezone.utc),log=lambda *x:None)
            self.assertEqual(fetch.call_count,9)
            self.assertGreater(data.get("image_archive_cursor",0),0)
    def test_clickable_credit_not_full_caption(self):
        a={"title":"Una porta","photo":"visioni-una-porta.webp","published":"2026-12-28T15:00:00+00:00","section":"visioni","slug":"una-porta","id":"p","summary":"Sommario","body":"Testo","source":"Anteprima News","own":True}
        card=update.card_html(a)
        self.assertIn('href="/notizie/una-porta.html#crediti-foto"',card)
        self.assertNotIn("Illustrazione originale Anteprima News",card)
        self.assertIn("Illustrazione originale Anteprima News",update.image_credit(a,True))
    def test_photo_shapes(self):
        from PIL import Image
        with TemporaryDirectory() as temp:
            path=Path(temp)/"portrait.webp"
            Image.new("RGB",(500,900)).save(path)
            self.assertEqual(update.local_photo_dimensions(str(path)),(500,900))
        with patch.object(update,"editorial_image",return_value=update.SITE+"/foto/test.webp"), patch.object(update,"local_photo_dimensions",return_value=(500,900)):
            self.assertEqual(update.photo_shape({}),"photo-portrait")
        with patch.object(update,"editorial_image",return_value=update.SITE+"/foto/test.webp"), patch.object(update,"local_photo_dimensions",return_value=(1000,650)):
            self.assertEqual(update.photo_shape({}),"photo-landscape")
    def test_horizontal_derivative_has_no_bars_and_preserves_original(self):
        from PIL import Image
        with TemporaryDirectory() as temp:
            path=Path(temp)/"portrait.webp"
            Image.new("RGB",(500,900),"red").save(path)
            cwd=os.getcwd()
            try:
                os.chdir(temp)
                result=update.horizontal_local_photo("portrait.webp")
                with Image.open(result) as image:
                    self.assertEqual(image.size,(1280,720))
                    self.assertTrue(image.getpixel((640,360))[0]>200)
                    self.assertTrue(image.getpixel((0,0))[0]>200)
                with Image.open(path) as original:
                    self.assertEqual(original.size,(500,900))
            finally:
                os.chdir(cwd)
                update.horizontal_local_photo.cache_clear()
    def test_context_is_explicit_and_never_replaces_subject_photo(self):
        a={"title":"Harry Potter premiere","section":"tv","summary":"Sommario","published":"2026-12-29T08:00:00+00:00","slug":"potter","id":"p","body":"Testo","source":"Anteprima"}
        asset={"path":"/foto/notizie/"+"a"*20+".webp","subject":"Studio Tour","context":True,"author":"Autore","license":"CC BY 4.0","license_url":"https://creativecommons.org/licenses/by/4.0/","source":"https://commons.wikimedia.org/wiki/File:Example.jpg"}
        a["context_image"]=asset
        with patch.object(ir,"valid",side_effect=lambda x: isinstance(x,dict) and bool(x.get("path"))),patch.object(update,"horizontal_local_photo",side_effect=lambda p:p):
            self.assertIn("Immagine di contesto",update.latest_html_item(a))
            self.assertIn("immagine di contesto",update.image_credit(a,True))
            a["news_image"]={**asset,"context":False,"subject":"Foto specifica"}
            self.assertIn("Foto specifica",update.image_credit(a,True))
            self.assertNotIn("Immagine di contesto",update.latest_html_item(a))
    def test_share_brand_and_youtube(self):
        h=update.head("Anteprima","Descrizione",update.SITE)
        self.assertIn('property="og:image" content="'+update.BRAND_IMAGE+'"',h)
        self.assertIn('content="1200"',h)
        self.assertIn('content="630"',h)
        self.assertIn(update.YOUTUBE,update.header_html())
        self.assertIn(update.YOUTUBE,update.FOOTER)
        from PIL import Image
        with Image.open("foto/anteprima-social.jpg") as im:
            self.assertEqual(im.size,(1200,630))
    def test_no_last_update_banner(self):
        self.assertFalse(hasattr(update,"last_update_label"))
        self.assertNotIn("Aggiornato oggi",update.header_html())
        self.assertIn("Cerca",update.header_html())

if __name__=="__main__": main()
