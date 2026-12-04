"""Unloading one file of a multi-variant SwDataDefProps.

`ContainerBase._prune_file` walks the model top-down and drops the
unloaded file's nodes from every container, because `files.File.delete`
frees that file's parsed document the moment the walk is done: anything
still holding one of its `xml_node`s is left with a dangling pointer that
faults on the next read (`ModelReference._unload` calling `self.val()`,
for one).

Walk-up children are the trap. `SwDataDefProps` publishes `baseType` and
its siblings, but the storage lives on each `SwDataDefPropsConditional`
variant, and the public `props.baseType` accessor only ever exposes
*variant[0]*'s. So a descriptor-driven walk that reads `getattr(self,
name)` sees exactly one variant's copy, and recursing into the variants
themselves does not help — a conditional publishes no descriptor for
these children (only `variationPoint`).

This suite builds the shape that turns that into a use-after-free: three
files, two variants, and one variant contributed by two files, so that
pruning one of them has to reach a walk-up child of a variant the public
accessor never returns.
"""
import os
import unittest

from AutoMAT import LoadFile, autosar
from AutoMAT import files as _fileH
def unload(paths):
	for _p in paths:
		_fileH.get(_p).unload()

def _load(paths):
	for _p in paths:
		LoadFile(_p)
from AutoMAT.files import unloadallfiles
from AutoMAT.support import ModelNone

HERE = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(HERE, 'a.xml')   # variant v1: BASE-TYPE-REF only
B = os.path.join(HERE, 'b.xml')   # variant v2: BASE-TYPE-REF + COMPU-METHOD-REF
C = os.path.join(HERE, 'c.xml')   # variation point v2 again -> merges into variant v2
D = os.path.join(HERE, 'd.xml')   # variation point v1 again -> merges into variant v1
CAN_A = os.path.join(HERE, 'can_a.xml')   # CAN cluster, one physical channel
CAN_B = os.path.join(HERE, 'can_b.xml')   # same cluster, a second channel


def _count(container):
	"""Number of contributing xml nodes.

	Counting only copies node pointers; it never dereferences one, so it
	stays safe to call on a container that a missed prune left dangling —
	the assertion fails instead of faulting the whole test run."""
	return len(list(container._nodes()))


class WalkupVariantUnloadSuite(unittest.TestCase):
	"""Feature: unloading one file of a SwDataDefProps split over several files prunes the walk-up children (baseType, compuMethod) of *every* SwDataDefPropsConditional variant, not just variant[0]'s."""

	@classmethod
	def setUpClass(cls):
		_load([A, B, C])

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def setUp(self):
		unloadallfiles()
		_load([A, B, C])
		self.props = autosar.WvuSuite.sig.swDataDefProps

	def _variants(self):
		return list(self.props.swDataDefPropsVariant._list)

	def test_fixture_shape_is_two_variants_one_of_them_split(self):
		"""The precondition the rest of the suite rests on: b and c carry the
		variation point v2 so they merge into one variant, while a's v1 stands
		alone (variants are told apart by their variation point, not by their values). Without the second, file-split variant there is nothing
		the variant[0]-only accessor could miss."""
		variants = self._variants()
		self.assertEqual(len(variants), 2)
		self.assertEqual(sorted(_count(v) for v in variants), [1, 2])
		self.assertEqual(_count(self.props), 3)

	def test_walkup_child_of_every_variant_is_pruned(self):
		"""After unloading b, no variant may hold more nodes in a walk-up child
		than in the variant itself — an extra one is b's node, whose document
		is already freed."""
		unload([B])
		for i, variant in enumerate(self._variants()):
			expected = _count(variant)
			for name in ('baseType', 'compuMethod'):
				child = getattr(variant, '_inParent_' + name)()
				if child is ModelNone:
					continue
				self.assertEqual(
					_count(child), expected,
					f'variant[{i}]._inParent_{name}() kept a node from the '
					f'unloaded file (has {_count(child)}, variant has {expected})')

	def test_surviving_walkup_child_still_reads(self):
		"""The pruned refs must be readable afterwards: `val()` dereferences the
		primary node, which is precisely what faults when the stale one from the
		unloaded file was left in front."""
		unload([B])
		for variant in self._variants():
			base_type = variant._inParent_baseType()
			self.assertEqual(base_type.val(), '/WvuSuite/uint16')

	def test_remaining_files_unload_cleanly(self):
		"""Tearing the rest of the model down after the partial unload is where
		a missed prune actually crashes the process (`ModelReference._unload`
		reads `self.val()` off the freed node)."""
		unload([B])
		unload([A, C])
		self.assertFalse(hasattr(autosar, 'WvuSuite'))


class WalkupVariantDeleteSuite(unittest.TestCase):
	"""Feature: deleting a walk-up child during a prune clears the slot on the variant that actually holds it -- `_del_ContainerBase` addressing the storage as `variants[0]` would drop a sibling variant's child instead."""

	def setUp(self):
		unloadallfiles()
		# variant 1 (BASE-TYPE-REF only) comes from a + d, variant 2
		# (BASE-TYPE-REF + COMPU-METHOD-REF) only from b, so unloading b
		# deletes variant 2 outright while variant 1 must survive intact.
		_load([A, B, D])
		self.props = autosar.WvuSuite.sig.swDataDefProps

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def test_sibling_variant_keeps_its_child(self):
		variants = self.props.swDataDefPropsVariant._list
		self.assertEqual(sorted(_count(v) for v in variants), [1, 2])
		unload([B])
		survivors = self.props.swDataDefPropsVariant._list
		self.assertEqual(len(survivors), 1)
		base_type = survivors[0]._inParent_baseType()
		self.assertIsNot(base_type, ModelNone,
			'the surviving variant lost its baseType -- the delete cleared '
			'variants[0] instead of the variant that held the deleted child')
		self.assertEqual(_count(base_type), _count(survivors[0]))
		self.assertEqual(base_type.val(), '/WvuSuite/uint16')


class PluralWalkupUnloadSuite(unittest.TestCase):
	"""Feature: a PLURAL walk-up (`CanCluster.physicalChannel`) keeps its storage on the owner, so the prune must reach it through the owner's aggregating accessor -- routing it through the variants instead hits a `_inParent_<name>` the conditional does not publish, and the AttributeError is swallowed by `AutoMAT.unload`, aborting the prune half-done."""

	def setUp(self):
		unloadallfiles()
		_load([CAN_A, CAN_B])
		self.cluster = autosar.CanPruneSuite.Cl

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def test_plural_walkup_is_in_the_variant_map(self):
		"""Precondition: physicalChannel really is listed in `_walkup_variants`
		(that is what makes it look like a singular walk-up), while the
		conditional publishes no accessor for it."""
		owner = type(self.cluster)
		self.assertIn('physicalChannel', owner._walkup_variants)
		conditional = self.cluster.canClusterVariant._list[0]
		self.assertFalse(hasattr(type(conditional), '_inParent_physicalChannel'))

	def test_prune_does_not_raise_and_drops_only_one_channel(self):
		self.assertEqual(_count(self.cluster), 2)
		self.assertEqual(len(self.cluster.physicalChannel._list), 2)
		unload([CAN_A])
		cluster = autosar.CanPruneSuite.Cl
		self.assertEqual(_count(cluster), 1)
		self.assertEqual(len(cluster.physicalChannel._list), 1)
		self.assertEqual(cluster.physicalChannel[0].shortName.val(), 'Ch_b')
