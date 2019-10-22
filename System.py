def main(argv):
	from AutoMAT import *
	import enum
	import argparse
	
	parser = argparse.ArgumentParser(description='System Extract creator')
	parser.add_argument('-c', '--codeditems', help='codeditems list')
	parser.add_argument('-m', '--mappings', nargs='*', help='mapping csv files')
	parser.add_argument('-o', '--outputfile', help='output file name')
	args = parser.parse_args(argv)
	
	try:
		# delete content from previous run
		autosar.system.delete()
	except:pass
	# create the system element of the config
	sys = autosar.AR_PACKAGES.create_AR_PACKAGE(SHORT_NAME='system').create_ELEMENTS().create_SYSTEM(SHORT_NAME='system')
	
	# set the root composition reference
	sys.create_ROOT_SOFTWARE_COMPOSITIONS().create_ROOT_SW_COMPOSITION_PROTOTYPE(SHORT_NAME='RootSwComposition').create_SOFTWARE_COMPOSITION_TREF('/ecu/RootComposition')
	
	sys.create_CATEGORY('ECU_EXTRACT')
	sys.create_SYSTEM_VERSION('1.0.0')
	
	mappings = sys.create_MAPPINGS().create_SYSTEM_MAPPING(SHORT_NAME='ImplementationMappings').create_SW_IMPL_MAPPINGS()
	
	import csv
	
	# create the root composition and add refs to all SWCs
	with open(args.codeditems) as codedItemsFile:
		codedItems = csv.reader(codedItemsFile, delimiter=';')
		for swc in codedItems:
			instance = swc[0].lower()
			path = autosar.getRef(f'/{swc[0]}_pkg/{swc[0]}_imp/{swc[0]}')
			if path is None:
				# try service interface path
				path = autosar.getRef('/BSW_pkg/Services/'+swc[0]+'/'+swc[0])
				if path is None:		
					print('cannot find: ' +  swc[0])
					continue
			implmapping = mappings.create_SWC_TO_IMPL_MAPPING(SHORT_NAME=f'SwcToImplMapping_for_{swc[0]}_to_{swc[0].lower()}')
			implmapping.create_COMPONENT_IMPLEMENTATION_REF(path)
			implmapping.create_COMPONENT_IREFS().create_COMPONENT_IREF().create_CONTEXT_COMPOSITION_REF('/system/system/RootSwComposition')
			implmapping.COMPONENT_IREFS.COMPONENT_IREF[0].create_TARGET_COMPONENT_REF(f'/ecu/RootComposition/{swc[0].lower()}')
		
	datamappings = sys.MAPPINGS.create_SYSTEM_MAPPING(SHORT_NAME='SignalMappings').create_DATA_MAPPINGS()
	# add port connection mappings from list
	addedMappings = {}
	for file in args.mappings:
		with open(file) as mappingsFile:
			mappings = csv.reader(mappingsFile, delimiter=';')
		
			for mapping in mappings:
				if mapping[1].strip() == '' or mapping[0].strip() == '':
					# empty mapping, ignore
					continue
				swc,port=mapping[1].split('.')
				frame,sig=mapping[0].split('.')
				
				m=datamappings.create_SENDER_RECEIVER_TO_SIGNAL_MAPPING()
				iref=m.create_DATA_ELEMENT_IREF()
				try:
					contextComponent=autosar.getRef(f'/ecu/RootComposition/{swc.lower()}')
					iref.create_CONTEXT_COMPONENT_REF(contextComponent)
					iref.create_CONTEXT_COMPOSITION_REF('/system/system/RootSwComposition')
					port=getattr(contextComponent.TYPE_TREF.dest(),port)
					iref.create_CONTEXT_PORT_REF(port)
					if hasattr(port,'REQUIRED_INTERFACE_TREF'):
						data=port.REQUIRED_INTERFACE_TREF.dest().DATA_ELEMENTS.VARIABLE_DATA_PROTOTYPE[0]
					else:
						data=port.PROVIDED_INTERFACE_TREF.dest().DATA_ELEMENTS.VARIABLE_DATA_PROTOTYPE[0]
					iref.create_TARGET_DATA_PROTOTYPE_REF(data)
					m.create_SYSTEM_SIGNAL_REF('/SystemWeaver/SystemSignals/'+sig)
				except Exception as e:
					print(f'error: cannot create mapping {mapping}')
					m.delete()
		
	
				
	print('save to file')
	
	autosar.ecu.save('test3.xml')
	
	print('done')