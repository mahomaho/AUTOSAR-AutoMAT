from AutoMAT import *
import enum
import argparse

parser = argparse.ArgumentParser(description='System Extract creator')
parser.add_argument('-c', '--codeditems', help='codeditems list')
parser.add_argument('-m', '--mappings', nargs='*', help='mapping csv files')
parser.add_argument('-o', '--outputfile', help='output file name')
args = parser.parse_args(argv)

try:
	# remove content from previous run
	autosar.system.edit().remove()
except:pass
# create the system element of the config
sys = autosar.edit().AR_PACKAGEs.set(shortName='system').SYSTEMs.set(shortName='system')

# set the root composition reference
sys.ROOT_SW_COMPOSITION_PROTOTYPEs.SOFTWARE_COMPOSITION_TREF.set('/ecu/RootComposition/')

sys.CATEGORY.set('ECU_EXTRACT')
sys.SYSTEM_VERSION.set('1.0.0')

mappings = sys.MAPPINGS.SYSTEM_MAPPING.set()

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
				print 'cannot find: ' +  swc[0]
				continue
		root.COMPONENTS.SW_COMPONENT_PROTOTYPE.set(shortName=instance).TYPE_TREF.set(path)
	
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
				print 'warning: mapping with name ' + mappingName + ' already added'
				continue
			try:
				mo=root.CONNECTORS.ASSEMBLY_SW_CONNECTOR.set(shortName=mappingName)
				so = getattr(autosar.ecu.RootComposition,source.lower())
				mo.REQUESTER_IREF.CONTEXT_COMPONENT_REF.set(so)
				mo.REQUESTER_IREF.TARGET_R_PORT_REF.set(so.TYPE_TREF.dest().abspath()+'/'+sourceport)
				do = getattr(autosar.ecu.RootComposition,dest.lower())
				mo.PROVIDER_IREF.CONTEXT_COMPONENT_REF.set(do)
				mo.PROVIDER_IREF.TARGET_P_PORT_REF.set(do.TYPE_TREF.dest().abspath()+'/'+destport)
				addedMappings[mappingName] = None
			except:
				print 'error: cannot create mapping ' + mappingName
	

			
print 'save to file'

autosar.ecu.edit().save('test2.xml')

print 'done'