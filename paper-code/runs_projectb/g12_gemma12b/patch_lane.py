p = "/home/project-b/LJW/agentbench2/g12/ana/g4d_lane.sh"
s = open(p).read()
old = '''  elif [ "$KIND" = prep ]; then
    bash g4d_prep.sh $3 $G
    RC=$?
'''
new = old + '''  elif [ "$KIND" = am ]; then
    shift 2
    bash g12am_job.sh $G "$@"
    RC=$?
'''
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new)
h = "# G4D2 lane (G4D2_PLAN.md; two lanes share GPU 0, so the interrupted-job file is per port)."
assert s.count(h) == 1
s = s.replace(h, "# G12 lane (copy of the G4D2 lane; KIND am added: ID am STEP ARGS -> g12am_job.sh GPU STEP ARGS).")
open(p, "w").write(s)
print("ok")
