def main(argv):
	from AutoMAT import *
	import enum
	import argparse
	
	parser = argparse.ArgumentParser(description='ECU Composition creator')
	parser.add_argument('-c', '--codeditems', help='codeditems list')
	parser.add_argument('-m', '--mappings', nargs='*', help='mapping csv files')
	parser.add_argument('-o', '--outputfile', help='output file name')
	args = parser.parse_args(argv)
	
	try:
		# delete content from previous run
		autosar.ecu.delete()
	except:pass
	# create the root element of the config
	root = autosar.AR_PACKAGES.create_AR_PACKAGE(SHORT_NAME='ecu').create_ELEMENTS().create_COMPOSITION_SW_COMPONENT_TYPE(SHORT_NAME='RootComposition').create_COMPONENTS()
	
	import csv
	
	# create the root composition and add refs to all SWCs
	with open(args.codeditems) as codedItemsFile:
		codedItems = csv.reader(codedItemsFile, delimiter=';')
		for swc in codedItems:
			instance = swc[0].lower()
			path = autosar.getRef('/'+swc[0]+'_pkg/'+swc[0]+'_swc/'+swc[0])
			if path is None:
				# try service interface path
				path = autosar.getRef('/BSW_pkg/Services/'+swc[0]+'/'+swc[0])
				if path is None:		
					print('cannot find: ' +  swc[0])
					continue
			root.create_SW_COMPONENT_PROTOTYPE(SHORT_NAME=instance).create_TYPE_TREF(path)
	root = root.parent().create_CONNECTORS()
	# add port connection mappings from list
	addedMappings = {}
	for file in args.mappings:
		with open(file) as mappingsFile:
			mappings = csv.reader(mappingsFile, delimiter=';')
		
			for mapping in mappings:
				if mapping[1].strip() == '' or mapping[0].strip() == '':
					# empty mapping, ignore
					continue
				source,sourceport=mapping[1].split('.')
				sourceport = sourceport.strip('()')
				dest,destport=mapping[0].split('.')
				destport = destport.strip('()')
				if dest == 'IoHwAb' and destport.startswith('Pwm'):
					destport=destport+'DutyAndFreq'
					sourceport=sourceport+'DutyAndFreq'
								
				mappingName = '_'.join([source,sourceport,'to',dest,destport])
				if mappingName in addedMappings:
					print('warning: mapping with name ' + mappingName + ' already added')
					continue
				try:
					mo=root.create_ASSEMBLY_SW_CONNECTOR(SHORT_NAME=mappingName)
					so = getattr(autosar.ecu.RootComposition,source.lower())
					mo.create_REQUESTER_IREF().create_CONTEXT_COMPONENT_REF(so)
					mo.REQUESTER_IREF.create_TARGET_R_PORT_REF(so.TYPE_TREF.value()+'/'+sourceport)
					do = getattr(autosar.ecu.RootComposition,dest.lower())
					mo.create_PROVIDER_IREF().create_CONTEXT_COMPONENT_REF(do)
					mo.PROVIDER_IREF.create_TARGET_P_PORT_REF(do.TYPE_TREF.dest().abspath()+'/'+destport)
					addedMappings[mappingName] = None
				except Exception as e:
					print('error: cannot create mapping ' + mappingName)
		
	
				
	print('save to file')
	
	autosar.ecu.save('test2.xml')
	
	print('done')
