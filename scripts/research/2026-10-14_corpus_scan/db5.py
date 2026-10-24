import sqlite3, sys
db = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
print(db.execute("""select source, case when journal_tier='core' then 'core' when score>=20 then '20+' when score>=10 then '10-20' else '6-10' end b,
 count(*), sum(open_access), sum(ft_status='ok'), sum(language in ('한국어')), sum(ft_status='ok' and language='한국어') from records where selected=1 group by 1,2""").fetchall())
print(db.execute("select source, journal_tier, sum(open_access), count(*) from records where selected=1 group by 1,2").fetchall())
print("kci nonoa selected by year", db.execute("select substr(year,1,3), count(*), sum(open_access) from records where source='kci' and selected=1 group by 1").fetchall())
print("doaj ft null lang", db.execute("select language,count(*) from records where source='doaj' and selected=1 and ft_status is null group by 1 order by 2 desc limit 8").fetchall())
print("doaj pdf_ok lang", db.execute("select language,count(*) from records where source='doaj' and selected=1 and ft_status='ok' group by 1 order by 2 desc limit 12").fetchall())
print("dup ft sha", db.execute("select count(*), count(distinct ft_sha256) from records where ft_status='ok'").fetchall())
print("doi dup", db.execute("select count(*) from (select doi from records where selected=1 and doi!='' group by doi having count(*)>1)").fetchall())
