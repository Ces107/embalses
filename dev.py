# the pages with the figures already read (work file, not used on line)
import json,sys; import build
build.main({(a,e):{d:(x[0],x[1]) for d,x in r.items() if x[1]>0} for a,e,r in json.load(open(sys.argv[1]))})
