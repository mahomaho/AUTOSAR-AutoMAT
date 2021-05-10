from AutoMAT import *
from .support import *
#def __hash__ARObject(self):
#	return id(self)
#autosar_r4p0.Group.ARObject.__hash__=__hash__ARObject

#def __repr__ARObject(self):
#	return str(self.__repr__())
#autosar_r4p0.Group.ARObject.__repr__=__repr__ARObject

def __repr__EcucParameterValue_EcucAbstractReferenceValue(self):
	binding=self.ecucBinding()
	ret=self.parent().__repr__()+'.'+binding.name()
	if self.ecucBinding().upperMultiplicity()>1:
		return ret+f'[{binding.index(self)}]'
	return ret
autosar_r4p0.Group.EcucAbstractReferenceValue.__repr__=__repr__EcucParameterValue_EcucAbstractReferenceValue
autosar_r4p0.Group.EcucParameterValue.__repr__=__repr__EcucParameterValue_EcucAbstractReferenceValue

#autosar_r4p0.Group.EcucIndexableValue #alla
#AutoMAT.autosar_r4p0.Group.EcucContainerValue #containers
#autosar_r4p0.Group.EcucAbstractReferenceValue #refar
#autosar_r4p0.Group.EcucParameterValue #values

def __dir__Referrable_AUTOSAR(self):
	ret=[o for o in object.__dir__(self) if o[0]!='_' and getattr(self,o)!=ModelNone]
	ret.extend(c.shortName.val() for c in self._children if isinstance(c,autosar_r4p0.Group.Referrable))
	return ret
autosar_r4p0.Group.Referrable.__dir__=__dir__Referrable_AUTOSAR
autosar_r4p0.Group.AUTOSAR.__dir__=__dir__Referrable_AUTOSAR

def __getattr__Referrable_AUTOSAR(self,name):
	#ret=next((child for child in self._children if child._xml[0].findtext('{http://autosar.org/schema/r4.0}SHORT-NAME',None)==name),None)
	ret=next((child for child in self._children if isinstance(child,autosar_r4p0.Group.Referrable) and child.shortName.val()==name),None)
	if ret is None:
		raise AttributeError(f'No element named {name} in {self.__repr__()}')
	return ret
autosar_r4p0.Group.Referrable.__getattr__=__getattr__Referrable_AUTOSAR
autosar_r4p0.Group.AUTOSAR.__getattr__=__getattr__Referrable_AUTOSAR

def __dir__EcucModuleConfigurationValues_EcucContainerValue(self):
	ret=__dir__Referrable_AUTOSAR(self)
	try:
		_def=self.definition.ref()
		for c in self._children:
			try:
				cdef=c.definition.ref()
				if cdef._parent==_def and cdef.upperMultiplicity.val()==1:
					ret.append(cdef.shortName.val())
			except:pass
		try:
			ret.extend(c.shortName.val() for c in _def._children if isinstance(c,autosar_r4p0.Group.Referrable) and c.upperMultiplicity.val()!=1)
		except: pass
	except:pass
	return ret
autosar_r4p0.Group.EcucModuleConfigurationValues.__dir__=__dir__EcucModuleConfigurationValues_EcucContainerValue
autosar_r4p0.Group.EcucContainerValue.__dir__=__dir__EcucModuleConfigurationValues_EcucContainerValue

def __getattr__EcucModuleConfigurationValues_EcucContainerValue(self,name):
	_def=self.definition.ref()
	try:
		pdef=getattr(_def,name)
		if isinstance(pdef,autosar_r4p0.Group.EcucDefinitionElement):
			path=self.definition.val()+'/'+name
			if pdef.upperMultiplicity.val()==1:
				return next((child for child in self._children if hasattr(child,'definition') and child.definition.val()==path),ModelNone)
			else:
				def generator():
					for child in self._children:
						if isinstance(child,autosar_r4p0.Group.EcucIndexableValue):
							try:
								if child.definition.val()!=path:
									continue
							except:
								continue
							yield child
				return support.complexbase.EcucList(generator,self,pdef)
	except:
		pass
	return __getattr__Referrable_AUTOSAR(self,name)
autosar_r4p0.Group.EcucModuleConfigurationValues.__getattr__=__getattr__EcucModuleConfigurationValues_EcucContainerValue
autosar_r4p0.Group.EcucContainerValue.__getattr__=__getattr__EcucModuleConfigurationValues_EcucContainerValue

def references_Referrable(self):
	def generator():
		path=self.__repr__()
		for base in type(self).__mro__[1:-5]: # ignore self class, and obj and complexbase, groupbase and containerbase
			if hasattr(base,'_references'):
				for ref in base._references.get(path,()):
					yield ref
	return ModelList(generator)
autosar_r4p0.Group.Referrable.references=references_Referrable

def ecucAggregations_EcucContainerValue(self):
	def generator():
		definition=self.definition.ref()
		if hasattr(definition,'choice'):
			for d in definition.choice:
				yield support.complexbase.EcucAggregation(self,d)
		else:
			for d in definition.subContainer:
				yield support.complexbase.EcucAggregation(self,d)
			for d in definition.parameter:
				yield support.complexbase.EcucAggregation(self,d)
			for d in definition.reference:
				yield support.complexbase.EcucAggregation(self,d)
	return ModelList(generator)
autosar_r4p0.Group.EcucContainerValue.ecucAggregations=ecucAggregations_EcucContainerValue

def ecucAggregations_EcucModuleConfigurationValues(self):
	def generator():
		for d in self.definition.ref().container:
			yield support.complexbase.EcucAggregation(self,d)
	return ModelList(generator)
autosar_r4p0.Group.EcucModuleConfigurationValues.ecucAggregations=ecucAggregations_EcucModuleConfigurationValues

def ecucBinding_EcucIndexableValue(self):
	return support.complexbase.EcucAggregation(self.parent(),self.definition.ref())
#Group.EcucContainerValue.ecucBinding=ecucBinding
autosar_r4p0.Group.EcucIndexableValue.ecucBinding=ecucBinding_EcucIndexableValue

def val_LimitValueVariationPoint(self):
	val=super(autosar_r4p0.Group.LimitValueVariationPoint,self).val()
	intervalType=self.intervalType
	binding=self.binding().name()
	if intervalType=='infinite':
		if binding in ('lowerLimit','min'):
			return -math.inf
		return math.inf
	elif intervalType=='open':
		if binding in ('lowerLimit','min'):
			return val+sys.float_info.epsilon
		elif binding in ('upperLimit','max'):
			return val-sys.float_info.epsilon
	return val
autosar_r4p0.Group.LimitValueVariationPoint.val=val_LimitValueVariationPoint

class InstanceRef: #remove
	def __get__(self,instance,owner):
		return print('todo')
autosar_r4p0.Group.AtpInstanceRef.InstanceRef=InstanceRef()

