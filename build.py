"""Rebuild every feed in feeds/ from events.json.  pip install icalendar; python build.py
Fields: start + tz + hours for timed events, or date for all-day (time TBC).
weekly repeats forever; skip lists local start dates to leave out (add a one-off entry for a moved show).
Never change a uid once published: calendar apps use it to update an event."""
import json, pathlib
from datetime import datetime as D, date, timedelta as T, timezone
from zoneinfo import ZoneInfo
from icalendar import Calendar, Event, Timezone
FEEDS = {"raw":"WWE Raw","smackdown":"WWE SmackDown","nxt":"WWE NXT","wwe-ples":"WWE & NXT PLEs",
         "dynamite":"AEW Dynamite","collision":"AEW Collision","aew-ppvs":"AEW PPVs & specials",
         "impact":"TNA Impact","tna-ppvs":"TNA PPVs & specials"}
def zone(name, *rows):
    s = f"BEGIN:VTIMEZONE\nTZID:{name}\n"
    for k,d,m,b,f,t,n in rows:
        s += f"BEGIN:{k}\nDTSTART:{d}\nRRULE:FREQ=YEARLY;BYMONTH={m};BYDAY={b}\nTZOFFSETFROM:{f}\nTZOFFSETTO:{t}\nTZNAME:{n}\nEND:{k}\n"
    return (s + "END:VTIMEZONE\n").replace("\n", "\r\n")
ZONES = {
 "America/New_York": zone("America/New_York",("DAYLIGHT","20070311T020000",3,"2SU","-0500","-0400","EDT"),("STANDARD","20071104T020000",11,"1SU","-0400","-0500","EST")),
 "Europe/London": zone("Europe/London",("DAYLIGHT","19960331T010000",3,"-1SU","+0000","+0100","BST"),("STANDARD","19961027T020000",10,"-1SU","+0100","+0000","GMT"))}
events = json.loads(pathlib.Path("events.json").read_text(encoding="utf-8"))
assert len({e["uid"] for e in events}) == len(events), "duplicate uid"
assert all(e["feed"] in FEEDS for e in events), "unknown feed"
def make(e):
    v = Event(); v.add("uid", e["uid"] + "@wrestling-calendar")
    v.add("dtstamp", D(2026,12,28,14,tzinfo=timezone.utc)); v.add("summary", e["title"])
    if "date" in e:
        d = date.fromisoformat(e["date"]); v.add("dtstart", d); v.add("dtend", d + T(days=1)); v.add("status","TENTATIVE")
    else:
        assert e["tz"] in ZONES, "add a zone for " + e["tz"]
        z = ZoneInfo(e["tz"]); s = D.fromisoformat(e["start"]).replace(tzinfo=z)
        v.add("dtstart", s); v.add("dtend", s + T(hours=e["hours"]))
        if e.get("weekly"): v.add("rrule", {"FREQ":"WEEKLY"})
        for x in e.get("skip", []): v.add("exdate", D.combine(date.fromisoformat(x), s.time(), z))
    v.add("transp","TRANSPARENT"); v.add("description", e["notes"]); v.add("categories", [FEEDS[e["feed"]]])
    if e.get("location"): v.add("location", e["location"])
    return v
out = pathlib.Path("feeds"); out.mkdir(exist_ok=True)
def write(slug, name, evs):
    c = Calendar()
    for k,x in (("prodid","-//Wrestling Calendar//EN"),("version","2.0"),("calscale","GREGORIAN"),("method","PUBLISH"),("x-wr-calname",name)): c.add(k,x)
    c.add("refresh-interval", T(hours=12), parameters={"VALUE":"DURATION"}); c.add("x-published-ttl","PT12H")
    for z in ZONES:
        if any(e.get("tz") == z for e in evs): c.add_component(Timezone.from_ical(ZONES[z]))
    for e in evs: c.add_component(make(e))
    (out / f"{slug}.ics").write_bytes(c.to_ical())
for slug,name in FEEDS.items(): write(slug, name, [e for e in events if e["feed"] == slug])
write("everything", "Wrestling", events)
print("built", len(events), "events")
