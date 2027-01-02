"""Offline smoke tests for editorial publication and the generated site."""
import json
import sys
import types
from pathlib import Path
from unittest.mock import Mock
import unittest

# Test generation without making network/API calls.
sys.modules.setdefault("anthropic", types.ModuleType("anthropic"))
sys.modules.setdefault("feedparser", types.ModuleType("feedparser"))
import update

class EditorialTests(unittest.TestCase):
    def test_primary_navigation_support_and_archive_retained(self):
        header = update.header_html(show_ticker=False)
        self.assertIn('<a href="/sostieni.html">Sostienici</a>', header)
        self.assertNotIn('<a href="/archivio.html">Archivio</a>', header)
        self.assertIn("sostieni", update.STATIC_PAGES)

    def test_unique_images_on_page_across_sections_and_same_source(self):
        from unittest.mock import patch
        a={"url":"one","key":"https://example.org/a.jpg","asset":{"source":"https://commons.wikimedia.org/wiki/File:a.jpg"}}
        b={"url":"two","key":"https://example.org/crop.jpg","asset":a["asset"]}
        c={"url":"three","key":"https://example.org/b.jpg","asset":{}}
        with patch.object(update,"editorial_image",side_effect=lambda x:x["key"]),patch.object(update,"selected_image_asset",side_effect=lambda x:x["asset"]):
            g=update.PageImageGuard()
            self.assertTrue(g.allow(a))
            self.assertFalse(g.allow(b))
            self.assertTrue(g.allow(c))
            self.assertFalse(g.allow(c))
            self.assertTrue(update.PageImageGuard().allow(a))

    def test_visual_override_is_labeled_and_real_photo_wins(self):
        import tempfile, os
        from PIL import Image
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            old=os.getcwd()
            try:
                os.chdir(d)
                Path("foto").mkdir()
                Image.new("RGB",(1280,720),"red").save("foto/illustrazione-test.webp")
                Path("visual_overrides.json").write_text(json.dumps({"a":{"photo":"illustrazione-test.webp","alt":"Illustrazione IA: scena immaginaria"}}))
                a={"id":"a","title":"Test","body":"Testo","slug":"test","section":"tv"}
                update.apply_visual_overrides({"articles":[a]})
                self.assertIn("Illustrazione IA",update.credit_link(a))
                self.assertIn("non è un fotogramma",update.image_credit(a))
                a["news_image"]={"path":"/foto/notizie/real.webp","subject":"Foto reale","source":"https://commons.wikimedia.org/wiki/File:real.jpg"}
                with patch.object(update.image_registry,"valid",side_effect=lambda x:x==a["news_image"]),patch.object(update,"horizontal_local_photo",side_effect=lambda x:x):
                    self.assertTrue(update.editorial_image(a).endswith("real.webp"))
            finally:
                os.chdir(old)
                update.local_photo_dimensions.cache_clear()

    def test_home_lead_rotates_after_four_hours(self):
        from datetime import datetime, timedelta
        from unittest.mock import patch
        now=datetime(2027,1,1,12,tzinfo=update.ROME)
        def row(i,h,priority):
            ts=(now-timedelta(hours=h)).isoformat()
            return dict(id=i,title=i,section="cinema",published=ts,source_published=ts,priority=priority)
        older=row("important",4,5)
        fresh=row("newest",1,2)
        medium=row("priority",2,4)
        with patch.object(update,"editorial_image",return_value=None):
            self.assertEqual(update.home_lead([older,fresh,medium],now),medium)
            self.assertEqual(update.home_lead([older,fresh,medium],now+timedelta(hours=2)),fresh)
            self.assertEqual(update.home_lead([older,fresh,medium],now+timedelta(hours=7)),fresh)
            self.assertEqual(update.home_lead([older],now),older)
            self.assertIsNone(update.home_lead([],now))

    def test_frontpage_unique_recent_and_weekly_content(self):
        from datetime import datetime, timedelta
        from unittest.mock import patch
        now=datetime(2026,12,30,20,tzinfo=update.ROME)
        def row(i,h,sec="cinema",**kwargs):
            t=(now-timedelta(hours=h)).isoformat()
            return dict(id=str(i),section=sec,title=f"Titolo notizia {i}",summary="Sintesi",body="Testo",slug=f"n-{i}",published=t,source_published=t,url=f"https://example.org/{i}",priority=3,**kwargs)
        arts=[row(1,1),row(2,2),row(3,3,"tv"),row(4,4,"industria"),row(5,5),row(6,6),row(7,7),row(8,8),row(9,9),row(10,55,"tv"),row(11,95,"industria"),row(12,180,"industria"),row(13,-1),row(14,15,"attualita",sponsor="Test"),row(15,100,"visioni",own=True)]
        recycled=row(16,3);recycled["source_published"]=(now-timedelta(days=10)).isoformat();arts.append(recycled)
        with patch.object(update,"editorial_image",return_value=None):
            lead,secondary,latest,sections,visions=update.front_page_plan(arts,now)
            opening=[lead,*secondary]
            self.assertTrue(all(update.is_home_fresh(a,now) for a in opening))
            self.assertEqual(len(secondary),2)
            self.assertEqual([a["id"] for a in latest],[str(i) for i in range(1,10)])
            self.assertTrue({a["id"] for a in opening}.issubset({a["id"] for a in latest}))
            rows=opening+[a for _,_,items in sections for a in items]+visions
            ids=[a["id"] for a in rows]
            self.assertEqual(len(ids),len(set(ids)))
            self.assertIn("10",ids);self.assertIn("11",ids);self.assertNotIn("15",ids)
            self.assertTrue(set(ids).isdisjoint({"12","13","14","16"}))
            page=update.render_frontpage(arts,now)
            self.assertIn('class="home-page"',page)
            self.assertIn("Dagli ultimi sette giorni",page)
            self.assertNotIn("Titolo notizia 16",page)
            self.assertNotIn("Ultime ore",page)
            self.assertNotIn('href="/sezione/visioni.html"',page)
            self.assertNotIn("Titolo notizia 15",page)
            self.assertEqual(page.count("<h1>"),1)
    def test_day_bound_headlines_expire_at_rome_midnight(self):
        from datetime import datetime, timedelta
        from unittest.mock import patch
        now=datetime(2027,1,1,10,tzinfo=update.ROME)
        stamp=(now-timedelta(hours=15)).isoformat()
        old={"id":"old","section":"cinema","title":"ArteKino, ultimo giorno per vedere i film","summary":"Sintesi","body":"Testo","slug":"old","published":stamp,"own":True,"priority":5}
        current={**old,"id":"new","slug":"new","title":"Stasera al cinema","published":now.isoformat()}
        durable={**old,"id":"durable","slug":"durable","title":"Cinema: i film dell'anno"}
        self.assertFalse(update.is_home_fresh(old,now,168))
        self.assertTrue(update.is_home_fresh(current,now))
        self.assertTrue(update.is_home_fresh(durable,now))
        self.assertTrue(update.is_home_fresh(old,now-timedelta(hours=12)))
        with patch.object(update,"editorial_image",return_value=None):
            page=update.render_frontpage([old,current,durable],now)
            self.assertNotIn(old["title"],page)
            self.assertIn(current["title"],page)
            self.assertIn(update.esc(durable["title"]),page)

    def test_expired_programmes_never_released_or_promoted(self):
        from datetime import datetime
        from unittest.mock import patch
        now=datetime(2027,1,2,1,49,tzinfo=update.ROME)
        def row(i,title,source,body,section="tv",summary="Sintesi"):
            return dict(id=i,title=title,section=section,summary=summary,body=body,slug=i,
                        published="2027-01-02T00:20:00+01:00",source_published=source,
                        url="https://example.org/"+i,priority=3)
        cap=row("cap","Capodanno in Musica, Canale 5 va in diretta da Alghero",
                "2026-12-31T13:00:00+01:00","Giovedì 31 dicembre 2026 Canale 5 trasmette in diretta.")
        rai=row("rai","Capodanno 2027 su Rai 1: alle 21.30 La bella addormentata",
                "2027-01-01T20:00:00+01:00","La prima serata del primo gennaio 2027 su Rai 1 è dedicata al cinema.")
        future=row("future","Rai 1, il 5 gennaio va in onda il concerto",
                   "2027-01-01T20:00:00+01:00","Il 5 gennaio 2027 va in onda il concerto.")
        trailer=row("trailer","Ahsoka 2, il trailer completo: la serie arriva il 20 gennaio",
                    "2027-01-01T18:00:00+01:00","Nuovo trailer della serie.")
        report=row("report","Ascolti TV, Capodanno: Rai 1 al 37,4%",
                   "2027-01-01T10:00:00+01:00","Il 31 dicembre 2026 era in diretta il concerto.")
        for a in (cap,rai):
            self.assertFalse(update.current_editorial_day(a,now))
            self.assertFalse(update.queue_fresh(a,now))
            self.assertFalse(update.is_home_fresh(a,now,168))
        for a in (future,trailer,report):
            self.assertTrue(update.current_editorial_day(a,now))
            self.assertTrue(update.is_home_fresh(a,now))
        with patch.object(update,"editorial_image",return_value=None):
            page=update.render_frontpage([cap,rai,future,trailer,report],now)
            self.assertNotIn(cap["title"],page)
            self.assertNotIn(rai["title"],page)
            self.assertIn(trailer["title"],page)
        self.assertEqual(update.clean_publication_queue({"articles":[],"publication_queue":[cap,rai]},now),[])
    
    def test_latest_news_complete_chronological_feed_across_midnight(self):
        from datetime import datetime, timedelta, timezone
        from unittest.mock import patch
        now=datetime(2027,1,2,2,tzinfo=update.ROME)
        def row(i,h,**kwargs):
            t=(now-timedelta(hours=h)).astimezone(timezone.utc).isoformat()
            a=dict(id=str(i),section="cinema",title=f"Notizia {i:02}",summary="Sintesi",body="Testo",slug=f"n-{i}",published=t,source_published=t,url=f"https://example.org/{i}",priority=3)
            a.update(kwargs)
            return a
        all_rows=[row(i,i) for i in range(1,21)]
        all_rows[2].update(tags=["Da vedere"],guide_until="2027-01-03")
        all_rows[3].update(tags=["Cinema da riscoprire"])
        # A legitimate piece from a source 25h old now but fresh at publication
        # must retain its position in the full 24-hour publication chronicle.
        all_rows[19]["source_published"]=(now-timedelta(hours=25)).isoformat()
        self.assertFalse(update.is_home_fresh(all_rows[19],now,24))
        expired=row(21,2,title="Palinsesto: stasera in tv",section="tv",source_published="2027-01-01T10:00:00+01:00")
        old=row(22,25)
        future=row(23,-1)
        stale=row(24,1,source_published="2026-12-29T10:00:00+01:00")
        ad=row(25,1,sponsor="partner")
        arts=list(reversed(all_rows))+[all_rows[0],expired,old,future,stale,ad]
        with patch.object(update,"editorial_image",return_value=None):
            lead,secondary,latest,sections,rediscovery=update.front_page_plan(arts,now)
            self.assertEqual([a["id"] for a in latest],[str(i) for i in range(1,21)])
            self.assertIn(lead,latest)
            self.assertTrue(all(a in latest for a in secondary))
            timeline=update.render_latest_timeline(latest)
            self.assertEqual(timeline.count("<li>"),20)
            self.assertIn("20 notizie nelle ultime 24 ore",timeline)
            self.assertIn("23:00 · 1 gennaio 2027",timeline)
            self.assertEqual([timeline.index(f"Notizia {i:02}") for i in range(1,21)],sorted(timeline.index(f"Notizia {i:02}") for i in range(1,21)))
            self.assertNotIn("Palinsesto: stasera in tv",timeline)
            page=update.render_frontpage([all_rows[2]],now)
            self.assertIn("Ultime notizie",page)
            self.assertIn("Notizia 03",page)

    def test_frontpage_no_current_news_does_not_promote_old_article(self):
        from datetime import datetime, timedelta
        now=datetime(2026,12,30,20,tzinfo=update.ROME)
        t=(now-timedelta(days=3)).isoformat()
        art={"id":"old","section":"cinema","title":"Vecchio articolo","summary":"Sintesi","body":"Testo","slug":"vecchio","published":t,"source_published":t,"url":"https://example.org/a"}
        lead,secondary,latest,sections,visions=update.front_page_plan([art],now)
        self.assertIsNone(lead);self.assertFalse(secondary);self.assertFalse(latest)
        self.assertEqual(sections[0][2],[art])
        page=update.render_frontpage([art],now)
        self.assertIn("Non ci sono nuove notizie nelle ultime 48 ore",page)
        self.assertIn("Dagli ultimi sette giorni",page)
    def test_da_vedere_current_once_and_expired_hidden(self):
        from datetime import datetime, timedelta
        from unittest.mock import patch
        now=datetime(2026,12,30,22,tzinfo=update.ROME)
        def row(i,h,guide=False,expiry=None):
            t=(now-timedelta(hours=h)).isoformat()
            a=dict(id=i,section="tv",title="Titolo "+i,summary="Sintesi",body="Testo",slug=i,published=t,url=f"https://example.org/{i}",own=True,tags=["Da vedere"] if guide else [])
            if expiry: a["guide_until"]=expiry
            return a
        live=row("guida-serata",1,True,"2026-12-31")
        month=row("guida-mese",2,True,"2027-01-31")
        old=row("guida-scaduta",3,True,"2026-12-29")
        regular=row("notizia",4)
        arts=[live,month,old,regular]
        with patch.object(update,"editorial_image",return_value=None):
            self.assertEqual(update.guide_articles(arts,now),[live,month])
            home=update.render_frontpage(arts,now)
            self.assertIn('id="da-vedere"',home)
            self.assertEqual(home.count("Titolo guida-serata"),2)  # card + independent timeline
            self.assertEqual(home.count("Titolo guida-mese"),2)
            self.assertNotIn("Titolo guida-scaduta",home)
            self.assertIn("Titolo notizia",home)
        with patch.object(update,"write") as writer:
            update.render_guides(arts,now)
            page=writer.call_args.args[1]
            self.assertIn("Guide attuali",page)
            self.assertIn("Guide precedenti",page)
            self.assertIn("Titolo guida-scaduta",page)
        self.assertFalse(update.guide_active(live,now+timedelta(days=2)))
        self.assertTrue(update.guide_active(month,now+timedelta(days=2)))

    def test_rediscovery_curated_unique_and_archived(self):
        from datetime import datetime, timedelta
        from unittest.mock import patch
        now=datetime(2026,12,31,20,tzinfo=update.ROME)
        def row(i,h,tags=None,section="cinema",**kwargs):
            t=(now-timedelta(hours=h)).isoformat()
            return dict(id=str(i),section=section,title=f"Titolo {i}",summary="Sintesi",body="Testo",slug=f"n-{i}",published=t,source_published=t,url=f"https://example.org/{i}",tags=tags or [],priority=3,**kwargs)
        arts=[row("r",24,["Cinema da riscoprire"]),row("s",200,["Cinema da riscoprire"]),row("n",1),row("v",1,section="visioni",own=True),row("future",-2,["Cinema da riscoprire"]),row("ad",1,["Cinema da riscoprire"],sponsor="partner")]
        with patch.object(update,"editorial_image",return_value=None):
            page=update.render_frontpage(arts,now)
            self.assertIn('id="cinema-da-riscoprire"',page)
            self.assertEqual(page.count("Titolo r"),2)  # curated card + independent timeline
            self.assertEqual(page.count("Titolo s"),1)
            self.assertNotIn("Titolo v",page)
            self.assertNotIn("Titolo future",page)
            self.assertNotIn("Titolo ad",page)
            self.assertNotIn('href="/sezione/visioni.html"',page)
        with patch.object(update,"write") as writer:
            update.render_rediscovery(arts,now)
            self.assertEqual(writer.call_args.args[0],"cinema-da-riscoprire.html")
            self.assertIn("Titolo s",writer.call_args.args[1])
            self.assertNotIn("Titolo future",writer.call_args.args[1])

    def test_curated_source_expansion_and_primary_hosts(self):
        names={n for n,_ in update.PRIMARY_NEWSROOMS}
        self.assertIn("ANICA",names)
        self.assertIn("Festival de Cannes",names)
        self.assertIn("Disney+ Press",names)
        self.assertIn("Repubblica Spettacoli",update.ITALIAN_NAMES)
        self.assertEqual(len(update.PRIMARY_NEWSROOMS),34)
        self.assertEqual(len(update.AUTH_EDITORIAL_SITES),13)
        self.assertEqual(len({n for n,_ in update.EXTRA_DIRECT_FEEDS}),len(update.EXTRA_DIRECT_FEEDS))
    def test_news_sitemap_requires_news_date_same_origin(self):
        raw=b'''<?xml version="1.0"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">
<url><loc>https://www.example.org/press1</loc><news:news><news:title>Film festival announces selection</news:title><news:publication_date>2026-12-29T15:00:00+01:00</news:publication_date></news:news></url>
<url><loc>https://other.org/press</loc><news:news><news:title>External</news:title><news:publication_date>2026-12-29T15:00:00Z</news:publication_date></news:news></url>
<url><loc>https://example.org/old</loc><lastmod>2026-12-29</lastmod></url>
<url><loc>https://example.org/date-only</loc><news:news><news:title>Unknown time</news:title><news:publication_date>2026-12-29</news:publication_date></news:news></url>
</urlset>'''
        entries=update.news_sitemap_entries(raw,"https://www.example.org/news-sitemap.xml")
        self.assertEqual(len(entries),1)
        self.assertEqual(entries[0]["link"],"https://www.example.org/press1")
        self.assertEqual(entries[0]["published_parsed"][:5],(2026,12,29,14,0))
        self.assertEqual(update.news_sitemap_entries(b'<!DOCTYPE urlset [<!ENTITY x "x">]><urlset/>',"https://example.org/news.xml"),[])
    def test_discovery_only_advertised_same_origin_sitemaps(self):
        from unittest.mock import patch
        robots=b"Sitemap: https://unrelated.org/news.xml\nSitemap: https://example.org/regular.xml\nSitemap: https://example.org/news.xml"
        with patch.object(update,"fetch",side_effect=[robots,b"<xml/>"]) as f, patch.object(update,"news_sitemap_entries",return_value=[{"title":"news"}]):
            self.assertEqual(update.find_news_sitemap("https://example.org/press"),"https://example.org/news.xml")
            self.assertEqual(f.call_count,2)
    def test_expanded_feeds_and_candidate_filter(self):
        names={n for n,_ in update.EXTRA_DIRECT_FEEDS}
        self.assertIn("Variety",names)
        self.assertIn("The Hollywood Reporter",names)
        self.assertFalse(update.usable_feed_url("https://example.org/comments/feed"))
        self.assertFalse(update.usable_feed_url("https://www.youtube.com/feeds/videos.xml"))
        self.assertTrue(update.usable_feed_url("https://example.org/rss"))
        self.assertTrue(update.low_value_candidate({"title":"Anticipazioni delle puntate di una soap"}))
        self.assertFalse(update.low_value_candidate({"title":"Rai annuncia una nuova serie da gennaio"}))
    def test_balanced_attempts_and_budgeted_repair(self):
        from datetime import datetime
        limits=[update.draft_quota(datetime(2026,12,30,h)) for h in range(0,24,3)]
        self.assertEqual(limits,[16,24,40,56,72,84,92,96])
        w={"attempts":11}
        self.assertTrue(update.reserve_format_repair(w,12,0))
        self.assertEqual(update.editorial_units(w),12)
        self.assertFalse(update.reserve_format_repair(w,12,0))
        self.assertFalse(update.reserve_format_repair({"attempts":1,"repairs":12},96,0))
    def test_cheap_triage_is_bounded_and_never_drops_candidates(self):
        candidates=[{"source":"ANSA Cinema","title":f"Annuncio {i}","snippet":"Dettaglio","id":str(i)} for i in range(10)]
        c=Mock();c.messages.create.return_value.content=[types.SimpleNamespace(type="tool_use",input={"indices":[7,2,7,-1,99,True]})]
        state={"attempts":1}
        ranked=update.prioritize_with_claude(c,candidates,[],state,12,0)
        self.assertEqual([x['id'] for x in ranked[:2]],["7","2"])
        self.assertEqual(len(ranked),len(candidates))
        self.assertEqual(update.editorial_units(state),2)
        self.assertEqual(c.messages.create.call_args.kwargs['model'],update.MODEL_CHEAP)
        c.reset_mock();state={"attempts":11}
        self.assertEqual(update.prioritize_with_claude(c,candidates,[],state,12,0),candidates)
        c.messages.create.assert_not_called()
    def test_triage_failure_does_not_skip_candidates(self):
        c=Mock();c.messages.create.side_effect=RuntimeError("failure")
        candidates=[{"source":"ANSA Cinema","title":f"Annuncio {i}","snippet":"Dettaglio"} for i in range(10)]
        data={};self.assertEqual(update.prioritize_with_claude(c,candidates,[],data,12,0),candidates)
        self.assertEqual(update.editorial_units(data),1)
    def test_news_brief_minimum_is_not_unbounded(self):
        self.assertEqual(update.NEWS_BRIEF_MIN,50)
        self.assertEqual(update.rejection_category("Claude: materiale insufficiente"),"selezione: evidenza insufficiente")
        self.assertEqual(update.rejection_category("Claude: opinione, non notizia"),"selezione: non notizia")

    def test_queue_requires_valid_visual_and_preserves_pending(self):
        from datetime import datetime, timezone
        from unittest.mock import patch
        now=datetime(2026,12,30,17,tzinfo=timezone.utc)
        a={"id":"a","title":"Una nuova distribuzione italiana","section":"cinema","summary":"Testo","body":"Testo","slug":"a","url":"https://example.org/a","published":now.isoformat(),"source_published":now.isoformat()}
        b={**a,"id":"b","title":"Festival apre la selezione","slug":"b","url":"https://example.org/b","news_image":{"path":"valid"}}
        expired={**a,"id":"old","title":"Notizia scaduta","slug":"old","source_published":"2026-12-27T00:00:00+00:00"}
        data={"articles":[],"publication_queue":[a,b,expired]}
        with patch.object(update.image_registry,"valid",side_effect=lambda x: bool(x and x.get("path")=="valid")):
            self.assertEqual(update.release_publication_queue(data,now,1),1)
            self.assertEqual([x["id"] for x in data["articles"]],["b"])
            self.assertEqual([x["id"] for x in data["publication_queue"]],["a"])
            self.assertEqual(update.release_publication_queue(data,now,1),0)
            data["publication_queue"][0]["context_image"]={"path":"valid"}
            self.assertEqual(update.release_publication_queue(data,now,1),1)
            self.assertEqual(update.release_publication_queue(data,now,1),0)
        self.assertEqual(len(data["articles"]),2)

    def test_deep_review_can_become_complete_short_news(self):
        client=Mock()
        body=("Il film arriva in sala il 31 gennaio. La distribuzione ha annunciato una nuova data per le proiezioni. "
              "Il lungometraggio racconta la vicenda di un insegnante. La presentazione del cast si terrà a Roma. "
              "Il regista ha lavorato alla sceneggiatura con la produttrice e ha girato le scene a Torino. "
              "La produzione è iniziata a marzo e le riprese si sono concluse nel mese di settembre.")
        art={"title":"Il film arriva nelle sale","summary":"Le proiezioni iniziano a gennaio dopo le riprese a Torino.","body":body,"source":"ANSA","deep":True}
        client.messages.create.return_value.content=[types.SimpleNamespace(type="tool_use",input={"approve":True,"title":art["title"],"summary":art["summary"],"body":body})]
        self.assertIsNone(update.review(client,"materiale",art,230,520))
        self.assertEqual(update.review(client,"materiale",art,230,520,allow_brief=True)["deep"],False)
    def test_formal_repair_never_overrides_editorial_rejection(self):
        from unittest.mock import patch
        item={"id":"abc","source":"Test","url":"https://example.org/a","title":"Annuncio di un film","snippet":"Materiale","published":"2026-12-29T12:00:00+00:00"}
        draft={"publish":True,"section":"cinema","title":"Titolo di una nuova pellicola","summary":"Un sommario informativo e sufficientemente dettagliato.","body":"La produzione del film avviene a Roma. "*12}
        client=Mock()
        client.messages.create.return_value.content=[types.SimpleNamespace(type="tool_use",input=draft)]
        reserve=Mock(return_value=True)
        with patch.object(update,"review",side_effect=lambda *a,**k: a[5].append("rifiuto del caporedattore")) as reviewer:
            art,reason=update.rewrite(client,item,reserve_repair=reserve)
        self.assertIsNone(art)
        self.assertEqual(reason,"revisione: rifiuto del caporedattore")
        reserve.assert_not_called()
        self.assertEqual(reviewer.call_count,1)
    def test_preflight_saves_paid_drafts_without_discarding_updates(self):
        article = {"url":"https://www.example.org/a","original_title":"A film opens in Rome this Friday"}
        self.assertTrue(update.preflight_duplicate({"url":"https://example.org/a","title":"Other headline"},[article]))
        self.assertTrue(update.preflight_duplicate({"url":"https://example.org/b","title":"A film opens in Rome this Friday"},[article]))
        self.assertFalse(update.preflight_duplicate({"url":"https://example.org/b","title":"A film opens in Rome next Friday"},[article]))
        self.assertFalse(update.sufficient_evidence({"snippet":"Short teaser"}, ""))
        self.assertTrue(update.sufficient_evidence({"snippet":""}, "word "*60))
    def test_archive_invalid_fails_closed(self):
        from unittest.mock import patch, mock_open
        with patch("os.path.exists",return_value=True), patch("builtins.open",mock_open(read_data='{"version":4,"articles":null}')):
            with self.assertRaises(RuntimeError):
                update.load_data()
    def test_review_uses_structured_haiku_and_fails_closed(self):
        client=Mock()
        art={"title":"Titolo precedente","summary":"Sommario abbastanza lungo per la verifica editoriale.","body":"parola "*85}
        client.messages.create.return_value=types.SimpleNamespace(content=[],stop_reason="end_turn")
        with self.assertRaisesRegex(update.Technical,"stop=end_turn"):
            update.review(client,"materiale",art,60,230)
        call=client.messages.create.call_args.kwargs
        self.assertEqual(call["model"],update.MODEL_REVIEW)
        self.assertEqual(call["tool_choice"],{"type":"tool","name":"rivedi"})
        self.assertEqual(set(update.REVIEW_TOOL["input_schema"]["required"]),{"approve","title","summary","body","note"})
        client.messages.create.return_value=types.SimpleNamespace(content=[types.SimpleNamespace(type="tool_use",input={"approve":True})],stop_reason="max_tokens")
        with self.assertRaisesRegex(update.Technical,"troncata"):
            update.review(client,"materiale",art,60,230)

    def test_review_diagnostic_and_stats(self):
        client=Mock()
        art={"title":"Titolo precedente","summary":"Sommario abbastanza lungo per la verifica editoriale.","body":"parola "*85}
        client.messages.create.return_value.content=[types.SimpleNamespace(type="tool_use",input={"approve":True,"title":"","summary":"","body":""})]
        reasons=[]
        self.assertIsNone(update.review(client,"materiale",art,60,230,reasons))
        self.assertEqual(reasons,["lunghezza titolo"])
        w={}
        update.count_editorial(w,update.rejection_category("revisione: lunghezza titolo"))
        self.assertEqual(w["outcomes"],{"revisione: lunghezza titolo":1})
    def test_quality_gate_fails_closed(self):
        client = Mock()
        art = {"title":"Notizia di cinema", "summary":"Sommario abbastanza lungo per la verifica editoriale.", "body":"parola "*85, "source":"ANSA"}
        client.messages.create.return_value.content = [types.SimpleNamespace(type="tool_use", input={"approve":True,"title":"", "body":"", "summary":""})]
        self.assertIsNone(update.review(client, "materiale", art, 60, 230))
    def test_rhetoric_gate(self):
        self.assertTrue(update.editorial_style_problem("Cinema","Sommario informativo","Nel materiale non sono indicati altri dettagli."))
        self.assertTrue(update.editorial_style_problem("Cinema","Sommario informativo","Secondo la fonte, le proiezioni riprenderanno a gennaio."))
        self.assertFalse(update.editorial_style_problem("Cinema","Sommario informativo","Secondo la Biennale, le proiezioni riprenderanno a gennaio."))
        self.assertTrue(update.editorial_style_problem("Film","Il film torna nelle sale italiane il prossimo venerdì con una copia restaurata","Il film torna nelle sale italiane il prossimo venerdì con una copia restaurata."))
        self.assertFalse(update.editorial_style_problem("Il film torna in sala","Proiezioni da gennaio.","La distribuzione ha fissato l'uscita al 15 gennaio."))
    def test_newspaper_quality_gate_and_existing_queue(self):
        from datetime import datetime, timezone
        from unittest.mock import patch
        now=datetime(2027,1,1,11,tzinfo=timezone.utc)
        self.assertTrue(update.editorial_style_problem("Festival di gennaio","Il programma prevede dieci film.","Si apre un nuovo capitolo."))
        title="Il nuovo film di Rossi arriva nelle sale italiane"
        self.assertTrue(update.editorial_style_problem(title,"La distribuzione ha comunicato la data.",title+". Le proiezioni partono di venerdì."))
        self.assertFalse(update.editorial_style_problem(title,"La distribuzione ha comunicato la data.","A partire dal 15 gennaio il pubblico potrà vedere il film."))
        bad={"id":"bad","section":"cinema","title":"Festival di gennaio","summary":"Le proiezioni iniziano a Roma.","body":"Un appuntamento imperdibile.","slug":"bad","url":"https://example.org/bad","published":now.isoformat(),"news_image":{"path":"valid"}}
        good={**bad,"id":"good","slug":"good","title":"Una distribuzione italiana","body":"La distribuzione ha fissato l'uscita al 15 gennaio."}
        data={"articles":[],"publication_queue":[bad,good]}
        with patch.object(update.image_registry,"valid",return_value=True):
            self.assertEqual(update.release_publication_queue(data,now,2),1)
        self.assertEqual([x["id"] for x in data["articles"]],["good"])

    def test_review_rejects_boilerplate(self):
        client=Mock()
        art={"title":"Il trailer del film","summary":"Il film di Mario Rossi esce in sala il 31 gennaio.","body":"ANSA riporta la notizia.","source":"ANSA"}
        client.messages.create.return_value.content=[types.SimpleNamespace(type="tool_use",input={"approve":True,"title":art["title"],"summary":art["summary"],"body":"ANSA riporta la notizia. "+"parola "*75+"Resta da vedere."})]
        self.assertIsNone(update.review(client,"materiale",art,60,230))
    def test_source_is_not_required_in_body_and_remains_recorded(self):
        client=Mock()
        body=("Il film arriva in sala il 31 gennaio. La distribuzione ha annunciato una nuova data per le proiezioni. "
              "Il lungometraggio racconta la vicenda di un insegnante. La presentazione del cast si terrà a Roma. "
              "Il regista ha lavorato alla sceneggiatura con la produttrice e ha girato le scene a Torino. "
              "La produzione è iniziata a marzo e le riprese si sono concluse nel mese di settembre.")
        art={"title":"Il film arriva nelle sale","summary":"Le proiezioni iniziano a gennaio dopo le riprese a Torino.","body":body,"source":"ANSA"}
        client.messages.create.return_value.content=[types.SimpleNamespace(type="tool_use",input={"approve":True,"title":art["title"],"summary":art["summary"],"body":body})]
        self.assertIsNotNone(update.review(client,"materiale",art,60,230))
        self.assertEqual(update.source_note(art),"")
        self.assertNotIn("<a ",update.source_note(art))
    def test_remove_redundant_credit_preserve_substantive_attribution(self):
        art={"source":"Deadline","body":"Il film esce a gennaio, come riporta Deadline. Lo riporta Deadline. La distribuzione ha annunciato il cast."}
        self.assertEqual(update.display_body(art),"Il film esce a gennaio. La distribuzione ha annunciato il cast.")
        self.assertIn("Deadline",art["body"])
        art["body"]="Secondo Deadline, il film potrebbe arrivare a gennaio. Lo riporta Deadline."
        self.assertEqual(update.display_body(art),art["body"])
        art["body"]='In un’intervista a Deadline, il regista ha raccontato la lavorazione.'
        self.assertEqual(update.display_body(art),art["body"])
    def test_article_removes_publisher_backlink(self):
        from unittest.mock import patch
        a={"title":"Una notizia di cinema","summary":"Il film torna in sala con una nuova distribuzione.","slug":"test","section":"cinema","published":"2026-12-28T15:00:00+00:00","body":"Il film esce a gennaio, come riporta Deadline.","source":"Deadline","id":"test","url":"https://deadline.com/example"}
        with patch.object(update,"write") as out:
            update.render_article_page(a,[a],{})
            page=out.call_args.args[1]
        self.assertNotIn('href="https://deadline.com/example"',page)
        self.assertNotIn("Fonte consultata: Deadline",page)
        self.assertIn('"isBasedOn": "https://deadline.com/example"',page)
        self.assertIn("<p>Il film esce a gennaio.</p>",page)
    def test_quota_catches_up_without_increasing_daily_cap(self):
        from datetime import datetime
        quota=lambda hour, minute=0:update.publication_quota(datetime(2026,12,28,hour,minute,tzinfo=update.ROME))
        self.assertEqual(quota(0),2)
        self.assertEqual(quota(6),8)
        self.assertEqual(quota(7),9)
        self.assertLess(quota(14),20)
        self.assertEqual(quota(20),20)
        self.assertEqual(quota(23,59),20)
        self.assertEqual(update.PER_RUN_CAP,5)
    def test_candidate_priority_and_attempt_reserve(self):
        from datetime import datetime
        headline={"title":"Studio confirms release date","source":"Deadline","url":"https://deadline.com/news","foreign":True,"snippet":"x"*200}
        evergreen={"title":"10 Best Films Ranked","source":"Other","url":"https://example.com","foreign":True,"snippet":"x"*200}
        self.assertGreater(update.candidate_priority(headline),update.candidate_priority(evergreen))
        self.assertLess(update.draft_quota(datetime(2026,12,29,5)),update.draft_quota(datetime(2026,12,29,11)))
        self.assertLess(update.draft_quota(datetime(2026,12,29,11)),update.draft_quota(datetime(2026,12,29,19)))
    def test_editorial_override_preserves_identity_and_refuses_conflict(self):
        from unittest.mock import patch, mock_open
        a={"id":"n","title":"Titolo vecchio","summary":"Sommario vecchio","body":"Testo vecchio","slug":"originale","published":"2026-12-27","source":"ANSA"}
        changes={"n":{"previous":update.copy_fingerprint(a),"title":"Titolo rivisto","summary":"Sommario rivisto","body":"Testo rivisto"}}
        with patch("os.path.isfile",return_value=True), patch("builtins.open",mock_open(read_data=json.dumps(changes))):
            self.assertEqual(update.apply_editorial_overrides({"articles":[a]}),1)
            self.assertEqual(a["slug"],"originale")
            self.assertEqual(a["published"],"2026-12-27")
            self.assertEqual(a["source"],"ANSA")
            self.assertEqual(update.apply_editorial_overrides({"articles":[a]}),0)
            a.pop("editorial_revision")
            self.assertEqual(update.apply_editorial_overrides({"articles":[a]}),0)
    def test_source_disclosure_is_not_boilerplate(self):
        self.assertEqual(update.source_note({"source":"Deadline"}),"")
        self.assertNotIn("<a ",update.source_note({"source":"Deadline"}))
    def test_poster_film_not_selected(self):
        film = {"section":"cinema", "title":"Artificial", "poster":"https://static.tvmaze.com/example.jpg", "poster_credit":"TVmaze", "tags":["Artificial"]}
        self.assertIsNone(update.editorial_image(film))
        self.assertNotIn("static.tvmaze.com", update.cover(film))
        update.attach_poster({}, {"section":"cinema", "work":"Artificial"})
    def test_priority_and_new_sections(self):
        self.assertEqual(update.DAILY_CAP,20)
        self.assertIn("attualita",dict(update.SECTIONS))
        self.assertTrue(update.belongs_to_section({"section":"cinema", "title":"Box office Italia"},"industria"))
        self.assertGreater(update.editorial_rank({"title":"Box office Italia","published":"2026-12-27"}),update.editorial_rank({"title":"Teaser","published":"2026-12-28"}))
    def test_links_and_date(self):
        h=update.head("Titolo","Sommario","https://www.anteprimanews.com/notizie/test.html","article","https://example.com/image.jpg")
        self.assertIn('max-image-preview:large',h)
        self.assertIn('og:image',h)
        self.assertIn('summary_large_image',h)
    def test_news_sitemap_and_rss_only_confirmed_dates(self):
        from datetime import datetime
        from unittest.mock import patch
        import xml.etree.ElementTree as ET
        now=datetime(2026,12,29,12,tzinfo=update.ROME)
        new={"id":"n","title":"Cinema & cultura","summary":"Una nuova notizia verificata.",
             "slug":"nuovo","section":"cinema","body":"Testo","published":"2026-12-29T10:00:00+01:00",
             "source_published":"2026-12-29T08:00:00+01:00"}
        legacy={**new,"id":"l","slug":"legacy","published":"2026-12-29T09:00:00+01:00"}
        legacy.pop("source_published")
        old={**new,"id":"o","slug":"old","published":"2026-12-26T09:00:00+01:00"}
        own={**new,"id":"v","slug":"visione","section":"visioni","own":True}
        future={**new,"id":"f","slug":"future","published":"2027-01-01T10:00:00+01:00"}
        sponsor={**new,"id":"s","slug":"sponsor","sponsor":"Sponsor"}
        with patch.object(update,"write") as out:
            update.render_sitemap([new,legacy,old,own,future,sponsor],{},[],now)
            files={a.args[0]:a.args[1] for a in out.call_args_list}
        ns={"s":"http://www.sitemaps.org/schemas/sitemap/0.9","n":"http://www.google.com/schemas/sitemap-news/0.9"}
        news=ET.fromstring(files["news-sitemap.xml"])
        self.assertEqual(len(news),1)
        self.assertEqual(news.find("s:url/s:loc",ns).text,update.SITE+"/notizie/nuovo.html")
        self.assertEqual(news.find(".//n:publication_date",ns).text,new["published"])
        self.assertEqual(news.find(".//n:title",ns).text,new["title"])
        rss=ET.fromstring(files["rss.xml"])
        self.assertEqual(len(rss.findall("./channel/item")),4)
        self.assertNotIn("/legacy.html",files["rss.xml"])
        self.assertNotIn("/future.html",files["rss.xml"])
        main=ET.fromstring(files["sitemap.xml"])
        legacy_elem=next(u for u in main if u.find("s:loc",ns).text.endswith("/legacy.html"))
        self.assertIsNone(legacy_elem.find("s:lastmod",ns))
        self.assertIn("Sitemap: "+update.SITE+"/news-sitemap.xml",files["robots.txt"])
    def test_expired_tv_preview_remains_archived_not_in_news_feeds(self):
        from datetime import datetime
        from unittest.mock import patch
        now=datetime(2027,1,2,9,tzinfo=update.ROME)
        expired={"id":"expired","title":"Capodanno in Musica, Canale 5 va in diretta da Alghero con Panicucci",
                 "summary":"Il concerto di Capodanno in diretta da Alghero.","slug":"expired","section":"tv",
                 "body":"Giovedì 31 dicembre 2026 Canale 5 trasmette in diretta da Alghero.",
                 "published":"2027-01-02T00:20:00+01:00","source_published":"2026-12-31T13:00:00+01:00"}
        report={**expired,"id":"report","slug":"report","title":"Capodanno in Musica, gli ascolti della serata",
                "body":"Il concerto si è concluso il 31 dicembre 2026."}
        live={**expired,"id":"live","slug":"live","title":"Canale 5, il concerto va in diretta il 2 gennaio",
              "body":"Il 2 gennaio 2027 Canale 5 trasmette in diretta.",
              "source_published":"2027-01-02T00:00:00+01:00"}
        with patch.object(update,"write") as out:
            update.render_sitemap([expired,report,live],{},[],now)
            files={a.args[0]:a.args[1] for a in out.call_args_list}
        self.assertIn("/expired.html", files["sitemap.xml"])
        for name in ("news-sitemap.xml","rss.xml"):
            self.assertNotIn("/expired.html",files[name])
            self.assertIn("/report.html",files[name])
            self.assertIn("/live.html",files[name])
    def test_article_metadata_uses_real_dates_and_not_logo_as_photo(self):
        from unittest.mock import patch
        a={"title":"Una notizia reale","summary":"Nuovo dato sul cinema italiano.","slug":"test","section":"cinema",
           "published":"2026-12-29T06:25:00+00:00","source_published":"2026-12-29T05:30:00+00:00",
           "body":"Testo verificato.","source":"ANSA","id":"test","url":"https://example.com/news"}
        with patch.object(update,"write") as out:
            update.render_article_page(a,[a],{})
            page=out.call_args.args[1]
        self.assertIn('article:published_time',page)
        self.assertIn('<time datetime="2026-12-29T06:25:00+00:00">',page)
        self.assertNotIn('property="og:image"',page)
        self.assertIn('type="application/rss+xml"',page)
        self.assertIn('"datePublished": "2026-12-29T06:25:00+00:00"',page)
        self.assertIn('og:image',update.head("Anteprima","Notizie",update.SITE+"/"))
    def test_fallback_counts_with_main_desk(self):
        from datetime import datetime
        now=datetime(2026,12,31,10,tzinfo=update.ROME)
        data={"articles":[
            {"id":"main","published":"2026-12-30T23:21:00+00:00"},
            {"id":"fallback","published":now.isoformat(),"own":True,"editorial_origin":"fallback"},
            {"id":"manual","published":now.isoformat(),"own":True},
            {"id":"yesterday","published":"2026-12-30T22:59:00+00:00","editorial_origin":"fallback","own":True},
        ]}
        self.assertEqual([a["id"] for a in update.daily_automated_articles(data,now)],["main","fallback"])
    def test_fallback_parser_requires_evidence_and_body(self):
        from unittest.mock import patch
        import tempfile
        good = " ".join("parola"+str(i) for i in range(55))+"\n\n"+" ".join("termine"+str(i) for i in range(55))
        header="Titolo: Test redazione sostitutiva\nSezione: cinema\nSintesi: Una sintesi informativa originale.\nFirma: Redazione Anteprima News\nOrigine: fallback\n"
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"scrivi.txt"
            with patch.object(update,"OWN_FILE",str(path)), patch.object(update.editorial_desk,"read_articles",return_value=[]):
                path.write_text(header+"Evidenza: https://example.org/news\n---\n"+good,encoding="utf-8")
                items=update.read_own()
                self.assertEqual(items[0]["editorial_origin"],"fallback")
                self.assertEqual(items[0]["editorial_evidence"],["https://example.org/news"])
                self.assertEqual(items[0]["source"],"Redazione Anteprima News")
                path.write_text(header+"---\n"+good,encoding="utf-8")
                self.assertEqual(update.read_own(),[])
                path.write_text(header+"Evidenza: https://example.org/news\n---\nTroppo breve.",encoding="utf-8")
                self.assertEqual(update.read_own(),[])
    def test_reader_journey_related_and_social(self):
        from datetime import datetime
        now=datetime(2027,1,1,12,tzinfo=update.ROME)
        first={"id":"a","slug":"a","title":"Film al cinema","section":"cinema","body":"Testo","published":now.isoformat(),"own":True,"tags":["cinema italiano"]}
        close={**first,"id":"b","slug":"b","title":"Un nuovo film"}
        irrelevant={**first,"id":"c","slug":"c","title":"Altra notizia","section":"tv","tags":[]}
        duplicate={**close,"id":"d","slug":"d"}
        sponsor={**close,"id":"e","slug":"e","title":"Sponsor","sponsor":True}
        guide={**first,"id":"f","slug":"f","title":"Guida conclusa","tags":["da vedere","cinema italiano"],"guide_until":"2026-12-30"}
        rows=update.related_for(first,[first,close,irrelevant,duplicate,sponsor,guide],now)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["id"],"b")
        self.assertIn(update.INSTAGRAM,update.follow_panel())
        self.assertIn(update.YOUTUBE,update.follow_panel())
        self.assertIn(update.FACEBOOK,update.follow_panel())
        self.assertIn(update.FACEBOOK,update.header_html())
        self.assertIn(update.FACEBOOK,update.FOOTER)
        self.assertEqual(update.social_links().count(update.FACEBOOK),1)
    def test_newsletter_no_fake_collection_and_valid_preview(self):
        from datetime import datetime
        from unittest.mock import patch
        now=datetime(2027,1,1,12,tzinfo=update.ROME)
        first={"id":"a","slug":"a","title":"Film al cinema","section":"cinema","body":"Testo","summary":"Sommario","published":now.isoformat(),"own":True,"tags":[]}
        other={**first,"id":"b","slug":"b","title":"Notizia TV","section":"tv"}
        sponsor={**first,"id":"c","title":"Sponsor","sponsor":True}
        guide={**first,"id":"d","title":"Guida conclusa","tags":["da vedere"],"guide_until":"2026-12-30"}
        with patch.object(update,"NEWSLETTER_SIGNUP_URL",""),patch.object(update,"NEWSLETTER_REQUESTS_BY_EMAIL",False):
            self.assertIn("non è ancora attivo",update.newsletter_signup())
            self.assertNotIn("mailto:",update.newsletter_signup())
            with patch.object(update,"write") as write:
                update.render_newsletter([first,other,sponsor,guide],now)
                path,html=write.call_args.args
                self.assertEqual(path,"newsletter.html")
                self.assertIn("Film al cinema",html)
                self.assertIn("Notizia TV",html)
                self.assertNotIn("Guida conclusa",html)
                self.assertNotIn("Sponsor",html)
                self.assertNotIn('type="email"',html)
        with patch.object(update,"NEWSLETTER_REQUESTS_BY_EMAIL",True),patch.object(update,"NEWSLETTER_SIGNUP_URL",""):
            self.assertIn("mailto:",update.newsletter_signup())
            self.assertIn("Non sarai ancora iscritto",update.newsletter_signup())
        with patch.object(update,"NEWSLETTER_SIGNUP_URL","https://example.com/signup"):
            self.assertIn("https://example.com/signup",update.newsletter_signup())
    def test_original_article(self):
        items=update.read_own()
        self.assertTrue(any(x["section"]=="visioni" and len(x["body"].split())>250 for x in items))

if __name__=="__main__":
    unittest.main()
