from AutoMAT import *

def main(argv):
	import enum
	import argparse
	
	parser = argparse.ArgumentParser(description='System Extract creator')
	parser.add_argument('-c', '--codeditems', help='codeditems list')
	parser.add_argument('-m', '--mappings', nargs='*', help='mapping csv files')
	parser.add_argument('-o', '--outputfile', help='output file name')
	args = parser.parse_args(argv)
	
	sys=autosar.edit(file=args.outputfile)
	try:
		# delete content from previous run
		del sys.system
	except:pass
	# create the system element of the config
	sys=sys.AR_PACKAGES.AR_PACKAGE['system'].ELEMENTS.SYSTEM['system']
	
	# set the root composition reference
	sys.ROOT_SOFTWARE_COMPOSITIONS.ROOT_SW_COMPOSITION_PROTOTYPE['RootSwComposition'].SOFTWARE_COMPOSITION_TREF.value='/ecu/RootComposition'
	sys.ROOT_SOFTWARE_COMPOSITIONS.ROOT_SW_COMPOSITION_PROTOTYPE['RootSwComposition'].SOFTWARE_COMPOSITION_TREF.DEST='COMPOSITION-SW-COMPONENT-TYPE'
	sys.CATEGORY.value='ECU_EXTRACT'
	sys.SYSTEM_VERSION.value='1.0.0'
	
	mappings = sys.MAPPINGS.SYSTEM_MAPPING['ImplementationMappings'].SW_IMPL_MAPPINGS
	
	import csv
	
	# create the root composition and add refs to all SWCs
	with open(args.codeditems) as codedItemsFile:
		codedItems = csv.reader(codedItemsFile, delimiter=';')
		for swc in codedItems:
			instance = swc[0].lower()
			path = autosar.getRef(f'/{swc[0]}_pkg/{swc[0]}_imp/{swc[0]}')
			#if path is None:
			if path.isNone():
				# try service interface path
				path = autosar.getRef('/BSW_pkg/Services/'+swc[0]+'/'+swc[0])
				#if path is None:		
				if path.isNone():		
					print('cannot find: ' +  swc[0])
					continue
			implmapping = mappings.SWC_TO_IMPL_MAPPING[f'SwcToImplMapping_for_{swc[0]}_to_{swc[0].lower()}']
			implmapping.COMPONENT_IMPLEMENTATION_REF.dest=path
			implmapping.COMPONENT_IREFS.COMPONENT_IREF[0].CONTEXT_COMPOSITION_REF.dest=autosar.system.system.RootSwComposition
			implmapping.COMPONENT_IREFS.COMPONENT_IREF[0].TARGET_COMPONENT_REF.value=f'/ecu/RootComposition/{swc[0].lower()}'
			implmapping.COMPONENT_IREFS.COMPONENT_IREF[0].TARGET_COMPONENT_REF.DEST='SW-COMPONENT-PROTOTYPE'
		
	datamappings = sys.MAPPINGS.SYSTEM_MAPPING['SignalMappings'].DATA_MAPPINGS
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
				
				m=datamappings.SENDER_RECEIVER_TO_SIGNAL_MAPPING[-1]
				iref=m.DATA_ELEMENT_IREF
				try:
					contextComponent=autosar.getRef(f'/ecu/RootComposition/{swc.lower()}')
					iref.CONTEXT_COMPONENT_REF[0].dest=contextComponent
					iref.CONTEXT_COMPOSITION_REF.dest=autosar.system.system.RootSwComposition
					port=getattr(contextComponent.TYPE_TREF.dest,port)
					iref.CONTEXT_PORT_REF.dest=port
					if hasattr(port,'REQUIRED_INTERFACE_TREF'):
						data=port.REQUIRED_INTERFACE_TREF.dest.DATA_ELEMENTS.VARIABLE_DATA_PROTOTYPE[0]
					else:
						data=port.PROVIDED_INTERFACE_TREF.dest.DATA_ELEMENTS.VARIABLE_DATA_PROTOTYPE[0]
					iref.TARGET_DATA_PROTOTYPE_REF.dest=data
					m.SYSTEM_SIGNAL_REF.value='/SystemWeaver/SystemSignals/'+sig
					m.SYSTEM_SIGNAL_REF.DEST='SYSTEM-SIGNAL'
				except Exception as e:
					print(f'error: cannot create mapping {mapping}')
					m.delete()
		
	
				
	print('save to file')
	
	sys.save()
	
	print('done')