from AutoMAT import *
from collections import defaultdict
import enum
import argparse

def MarkArccoreImported(container):
	container.config().ADMIN_DATA.delete()
	sdg = container.config().create_ADMIN_DATA().create_SDGS().create_SDG()
	sdg.create_SD('Origin')
	sdg.create_SD('java.lang.String')
	sdg.create_SD('IMPORTED')

def main(argv):
	parser = argparse.ArgumentParser(description='System Extract creator')
	parser.add_argument('-e', '--ecu_instance', help='Autosar path to the ECU-INSTANCE object used for this software')
	parser.add_argument('-v', '--ecuc_value_collection', help='autosar path to ECUC-VALUE-COLLECTION element')
	#parser.add_argument('-m', '--mappings', nargs='*', help='mapping csv files')
	args = parser.parse_args(argv)
	
	evc = autosar.getRef(args.ecuc_value_collection)
	ecu = autosar.getRef(args.ecu_instance)
	
	system_signals = evc.ECU_EXTRACT_REF.dest().MAPPINGS.SYSTEM_MAPPING.DATA_MAPPINGS.SENDER_RECEIVER_TO_SIGNAL_MAPPING.SYSTEM_SIGNAL_REF.dest()
	#iPduTriggerings = defaultdict(list)
	linFrameTriggerings = set()
	canFrameTriggerings = set() #canif pdu
	canFramePorts = set() #can hohs
	canctrls = set()
	linctrls = set()
	pdus = defaultdict(list) #ecuc pdus
	xFrameTriggerings = defaultdict(list)
	
	for system_signal in system_signals:
		iSigs = system_signal.references().parent().select(lambda x: x.type_name() == 'I-SIGNAL')
		iSigTriggering = iSigs.references().parent().select(lambda x: x.type_name() == 'I-SIGNAL-TRIGGERING').next(lambda x:x.I_SIGNAL_PORT_REFS.I_SIGNAL_PORT_REF.dest().parent().parent()[0] == ecu)
		iPduTriggering = iSigTriggering.references().parent().select(lambda x:x.type_name() == 'PDU-TRIGGERING').next(lambda x:x.I_PDU_PORT_REFS.I_PDU_PORT_REF.dest().parent().parent()[0] == ecu)
		xFrameTriggering = iPduTriggering.references().parent().select(lambda x:x.type_name() in ['CAN-FRAME-TRIGGERING','LIN-FRAME-TRIGGERING']).next(lambda x:x.FRAME_PORT_REFS.FRAME_PORT_REF.dest().parent().parent()[0] == ecu)
		#iPduTriggerings[iPduTriggering].append(iSigTriggering)
		xFrameTriggerings[xFrameTriggering].append(iSigTriggering)
	
	EcuC=evc.ECUC_VALUES.ECUC_MODULE_CONFIGURATION_VALUES_REF_CONDITIONAL.ECUC_MODULE_CONFIGURATION_VALUES_REF.dest().next(lambda x:x.SHORT_NAME.value()=='EcuC').conf()
	EcuCPdus=set()
	PduR=evc.ECUC_VALUES.ECUC_MODULE_CONFIGURATION_VALUES_REF_CONDITIONAL.ECUC_MODULE_CONFIGURATION_VALUES_REF.dest().next(lambda x:x.SHORT_NAME.value()=='PduR').conf()
	PduRPdus=set()
	CanIf=evc.ECUC_VALUES.ECUC_MODULE_CONFIGURATION_VALUES_REF_CONDITIONAL.ECUC_MODULE_CONFIGURATION_VALUES_REF.dest().next(lambda x:x.SHORT_NAME.value()=='CanIf').conf()
	CanIfPdus=set()
	CanIfChannels=set()
	Com=evc.ECUC_VALUES.ECUC_MODULE_CONFIGURATION_VALUES_REF_CONDITIONAL.ECUC_MODULE_CONFIGURATION_VALUES_REF.dest().next(lambda x:x.SHORT_NAME.value()=='Com').conf()
	Can=evc.ECUC_VALUES.ECUC_MODULE_CONFIGURATION_VALUES_REF_CONDITIONAL.ECUC_MODULE_CONFIGURATION_VALUES_REF.dest().select(lambda x:x.SHORT_NAME.value()=='Can').conf()
	
	for cancontroller in set(ModelList(xFrameTriggerings.keys()).select(lambda x:x.type_name() == 'CAN-FRAME-TRIGGERING').FRAME_PORT_REFS.FRAME_PORT_REF.dest().parent().COMM_CONTROLLER_REF.dest()):
		
	
	
	for xFrameTriggering,iSigTriggerings in xFrameTriggerings.items():
		for iPduTriggering in xFrameTriggering.PDU_TRIGGERINGS.PDU_TRIGGERING_REF_CONDITIONAL.PDU_TRIGGERING_REF.dest():
			try:
				pdu = iPduTriggering.I_PDU_REF.dest()
				pduName = pdu.name()
				ecucPdu = EcuC.EcucPduCollection.Pdus.select(lambda x:x.name() == pduName)
				if len(ecucPdu) > 1:
					# someting wrong, delete them
					print('error: multiple EcuC PDus with name {pduName} found, all of them will be deleted and recreated')
					ecucPdu.delete()
					ecucPdu = ModelList()
				if len(ecucPdu) == 0:
					ecucPdu = EcuC.EcucPduCollection.create_Pdu(SHORT_NAME=pduName)
				else:
					ecucPdu = ecucPdu[0]
				MarkArccoreImported(ecucPdu)
				ecucPdu.set(PduLength=int(pdu.LENGTH.value(),0))
				#ecucPdu.create_SysTPduToFrameMappingRef(xFrameTriggering.FRAME_REF.dest().PDU_TO_FRAME_MAPPINGS)
				EcuCPdus.add(ecucPdu)
				#if ecucP
			except:
				print(f'error: Pdu with triggering name {iPduTriggering.name()} is not valid')
		if xFrameTriggering.type_name() == 'CAN-FRAME-TRIGGERING':
			can_name=xFrameTriggering.FRAME_PORT_REFS.FRAME_PORT_REF[0].dest().parent().COMM_CONTROLLER_REF.dest().name()
			cancontroller = Can.CanConfigSet.CanControllers.next(lambda x:x.name() == can_name)
			
			pduFrameTriggering = xFrameTriggering.PDU_TRIGGERINGS.PDU_TRIGGERING_REF_CONDITIONAL[0].PDU_TRIGGERING_REF.dest()
			if pduFrameTriggering.I_PDU_PORT_REFS.I_PDU_PORT_REF[0].dest().COMMUNICATION_DIRECTION == 'IN':
				
				# add the hrhs
				for framePort in xFrameTriggering.FRAME_PORT_REFS.FRAME_PORT_REF.dest():
					CanIfHrhCfgs = CanIf.CanIfInitCfg.CanIfInitHohCfgs.CanIfHrhCfgs.select(lambda x:x.name() == framePort.SHORT_NAME.value())
					if len(CanIfHrhCfgs) == 1:
						CanIfHrhCfg = CanIfHrhCfgs[0]
					else:
						if len(CanIfHrhCfgs) > 1:
							CanIfHrhCfgs.delete()
						CanIfHrhCfg = CanIf.CanIfInitCfg.CanIfInitHohCfgs.create_CanIfHrhCfg(SHORT_NAME=framePort.SHORT_NAME.value())
					MarkArccoreImported(CanIfHrhCfg)
	#				CanIfHrhCfg.set(
	#					CanIfHrhCanCtrlIdRef=,
	#					CanIfHrhSoftwareFilter=False,
	#					CanIfHrhIdSymRef=)
								
								
								
								
				CanIfRxPduCfgs = CanIf.CanIfInitCfg.CanIfRxPduCfgs.select(lambda x:x.name() == xFrameTriggering.SHORT_NAME.value())
				if len(CanIfRxPduCfgs) == 1:
					CanIfRxPduCfg = CanIfRxPduCfgs[0]
				else:
					if len(CanIfRxPduCfgs) > 1:
						CanIfRxPduCfgs.delete()
					CanIfRxPduCfg = CanIf.CanIfInitCfg.create_CanIfRxPduCfg(SHORT_NAME=xFrameTriggering.SHORT_NAME.value())
				MarkArccoreImported(CanIfRxPduCfg)
	#			CanIfRxPduCfg.set(
	#				CanIfRxPduCanId=int(xFrameTriggering.IDENTIFIER.value()),
	#				CanIfRxPduCanIdType=xFrameTriggering.CAN_ADDRESSING_MODE.value()+'_CAN',
	#				CanIfRxPduDlc=int(xFrameTriggering.FRAME_REF.dest().FRAME_LENGTH.value()),
	#				CanIfRxPduHrhIdRefs=,
	#				CanIfRxPduRef=ecucPdu,
	#				CanIfRxPduUserRxIndicationUL='PDUR')
		ecucPdu = EcuC.EcucPduCollection.Pdus.select(lambda x:x.name() == pduName)
				#iPduTriggerings.delete(iPduTriggering)
	# delete the old import not included in this import
	ModelList(set(EcuC.EcucPduCollection.Pdus.select(lambda x:x.config().ADMIN_DATA.SDGS.SDG.SD.select(lambda y:y.value() == 'IMPORTED').__len__() > 0)) - EcuCPdus).delete()
	
	
	
	
	EcuC.EcucPduCollection.Pdus.select(lambda x:not x.config().ADMIN_DATA.SDGS.SDG.SD.value().select(lambda x:x == 'IMPORTED').isNone())
	#LinIf=evc.ECUC_VALUES.ECUC_MODULE_CONFIGURATION_VALUES_REF_CONDITIONAL.ECUC_MODULE_CONFIGURATION_VALUES_REF.dest().next(lambda x:x.SHORT_NAME.value()=='LinIf').conf()
	#Lin=evc.ECUC_VALUES.ECUC_MODULE_CONFIGURATION_VALUES_REF_CONDITIONAL.ECUC_MODULE_CONFIGURATION_VALUES_REF.dest().next(lambda x:x.SHORT_NAME.value()=='Lin').conf()
	#ComM=evc.ECUC_VALUES.ECUC_MODULE_CONFIGURATION_VALUES_REF_CONDITIONAL.ECUC_MODULE_CONFIGURATION_VALUES_REF.dest().next(lambda x:x.SHORT_NAME.value()=='ComM').conf()
	#CanSM=evc.ECUC_VALUES.ECUC_MODULE_CONFIGURATION_VALUES_REF_CONDITIONAL.ECUC_MODULE_CONFIGURATION_VALUES_REF.dest().next(lambda x:x.SHORT_NAME.value()=='CanSM').conf()
	#LinSM=evc.ECUC_VALUES.ECUC_MODULE_CONFIGURATION_VALUES_REF_CONDITIONAL.ECUC_MODULE_CONFIGURATION_VALUES_REF.dest().next(lambda x:x.SHORT_NAME.value()=='LinSM').conf()
