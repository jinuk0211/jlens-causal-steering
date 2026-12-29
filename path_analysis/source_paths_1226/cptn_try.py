"""Trial of the neuron step on the eight old paths (KL only), a few texts of half 0: which order of the neurons needs the fewest? python cptn_try.py BENCH CASE HALF"""
import faulthandler, os, sys
faulthandler.dump_traceback_later(75, repeat=True)
os.environ.update(PRUNE_DIR="prune_try", ORDERS="signed,size")
import cptn_prune as Q
Q.fine(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(os.environ.get("LIMIT", 6)))
