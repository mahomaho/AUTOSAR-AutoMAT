import rpyc
conn = rpyc.connect('localhost', 18811, config = {"allow_all_attrs" : True,'allow_pickle':True})
autosar = conn.root.autosar
del conn
del rpyc