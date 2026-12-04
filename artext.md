# ARText Language Reference

ARText is a compact textual syntax for defining AUTOSAR Software Component Description (SWCD) models. Files are parsed by `artext.py` and compiled into AUTOSAR ARXML.

---

## Table of Contents

1. [Tokenization and Comments](#tokenization-and-comments)
2. [Naming and Keywords](#naming-and-keywords)
3. [File Structure](#file-structure)
4. [Package and Imports](#package-and-imports)
5. [Data Types](#data-types)
   - [Boolean](#boolean)
   - [Integer](#integer)
   - [Real](#real)
   - [String](#string)
   - [Enumeration](#enumeration)
   - [Fixed-point](#fixed-point)
   - [Array](#array)
   - [Record](#record)
   - [Application vs Implementation Flavors](#application-vs-implementation-flavors)
6. [Data Constraints](#data-constraints)
7. [Data Type Mapping Set](#data-type-mapping-set)
8. [Constants](#constants)
9. [Units](#units)
10. [Physical Dimensions](#physical-dimensions)
11. [Mode Groups](#mode-groups)
12. [Port Interfaces](#port-interfaces)
    - [Sender-Receiver Interface](#sender-receiver-interface)
    - [Client-Server Interface](#client-server-interface)
    - [Parameter Interface](#parameter-interface)
    - [Mode Switch Interface](#mode-switch-interface)
    - [Trigger Interface](#trigger-interface)
13. [Software Components](#software-components)
14. [Ports](#ports)
    - [Sender Port](#sender-port)
    - [Receiver Port](#receiver-port)
    - [SenderReceiver Port](#senderreceiver-port)
    - [Client Port](#client-port)
    - [Server Port](#server-port)
    - [ServerClient Port](#serverclient-port)
    - [Parameter Port](#parameter-port)
15. [Internal Behavior](#internal-behavior)
    - [Exclusive Areas](#exclusive-areas)
    - [Inter-runnable Variables](#inter-runnable-variables)
    - [Per-instance Parameters and Shared Parameters](#per-instance-parameters-and-shared-parameters)
    - [Per-instance Memories](#per-instance-memories)
    - [AR-typed Per-instance Memory](#ar-typed-per-instance-memory)
    - [Included Data Type Sets](#included-data-type-sets)
    - [Data Type Mappings in Behavior](#data-type-mappings-in-behavior)
    - [Port API Options](#port-api-options)
16. [Runnables](#runnables)
    - [Access Points inside Runnables](#access-points-inside-runnables)
    - [RTE Events inside Runnables](#rte-events-inside-runnables)
    - [Wait Points](#wait-points)
17. [Implementation](#implementation)
18. [Compositions](#compositions)
19. [Annotations](#annotations)

---

## Tokenization and Comments

The tokenizer (`WordIterator`) recognizes the following token types:

| Token form | Description |
|---|---|
| `identifier` | `[a-zA-Z_]\w*` — plain name |
| `^identifier` | Escaped keyword used as a name (see below) |
| `a.b.c` | Dot-separated reference path |
| `a.*` | Wildcard import/reference |
| `0x1F` | Hexadecimal integer literal |
| `42`, `-7` | Decimal integer literal |
| `1.5`, `-2.3e4` | Floating-point literal |
| `:LABEL` | Enum label reference (colon prefix) |
| `"text"` | String literal (double quotes) |
| `,`, `[`, `]`, `{`, `}`, `=` | Punctuation tokens |

**Line comments** — everything from `//` to end of line is ignored.

**Block comments** — `/* ... */` spanning any number of lines is ignored.

```artext
// This is a line comment

/* This is a
   block comment */
```

---

## Naming and Keywords

Short names must match `[a-zA-Z]\w*`. The `^` prefix escapes a reserved keyword so it can be used as a name. The caret is stripped from the resulting AUTOSAR model.

```artext
int ^int          // creates an integer data type named "int"
boolean ^boolean  // creates a boolean data type named "boolean"
```

References use dot-separated paths:

```artext
interfaces.srInterface        // qualified reference
datatypes.*                   // wildcard: import all elements
myPort.*                      // wildcard: all data elements on port
```

---

## File Structure

An ARText file has the following top-level structure:

```
package <path>
[import <ref>]*
[<declarations>]*
```

Every declaration in the file is placed inside the specified package.

---

## Package and Imports

### `package`

Declares the AUTOSAR package for all elements in this file. Sub-packages are separated by `.`.

**Syntax:**
```
package <packagePath>
```

**Examples:**
```artext
package RootPackage
package RootPackage.SubPackage
```

### `import`

Allows referencing elements from another package by short name only. Two forms: specific element or wildcard.

**Syntax:**
```
import <qualifiedRef>
import <package>.*
```

**Examples:**
```artext
package components
import interfaces.srInterface
import interfaces.csInterface
import datatypes.*
```

---

## Data Types

### Boolean

**Keyword:** `boolean`

**Syntax:**
```
boolean [app|impl] <name>
         [invalidValue true|false]
         [extends <baseTypeRef>]
```

**Examples:**
```artext
boolean myBoolean
boolean myBoolean2 invalidValue false
boolean myBoolean3 extends BooleanBaseType
boolean app myAppBool
boolean impl myImplBool
```

### Integer

**Keyword:** `int`

**Syntax:**
```
int [app|impl] <name>
    [min <value> [open|closed|infinite]]
    [max <value> [open|closed|infinite]]
    [unit <unitRef>]
    [constraint <dataConstraintRef>]
    [invalidValue <intValue>]
    [extends <baseTypeRef>]
    [typeEmitter "<string>"]
```

The default interval type for both `min` and `max` is `closed`. `min`/`max` and `constraint` cannot be used together.

**Examples:**
```artext
int myInt1
int myInt2 min 8 open max 9 closed
int myInt3 max 9
int myInt4 min 8
int myInt5 invalidValue -1
int myInt6 extends IntegerBaseType
int myInt7 min 1 max 5 constraint myConstraint
int myInt8 min 0 max 255 unit meter
```

### Real

**Keyword:** `real`

**Syntax:**
```
real [app|impl] <name>
     [min <value> [open|closed|infinite]]
     [max <value> [open|closed|infinite]]
     [encoding single|double]
     [allowNaN]
     [unit <unitRef>]
     [invalidValue <floatValue>]
     [extends <baseTypeRef>]
     [constraint <dataConstraintRef>]
     [typeEmitter "<string>"]
```

Special float values: `NaN`, `INF`, `-INF`.

**Examples:**
```artext
real myReal1
real myReal2 max 0.1 open
real myReal3 min 8.9
real myReal4 encoding double
real myReal5 allowNaN
real myReal6 invalidValue 0.0
real myReal7 extends refSwRealBaseType constraint myConstraint
```

### String

**Keyword:** `string`

**Syntax:**
```
string [app|impl] <name> length <maxChars> encoding "<encodingStr>"
       [invalidValue "<value>"]
       [extends <baseTypeRef>]
```

**Examples:**
```artext
string myString length 8 encoding "ISO-8859-1"
string myString2 length 9 encoding "ISO-8859-1" invalidValue "NULL"
string app myAppString length 10 encoding "UTF8"
```

### Enumeration

**Keyword:** `enum`

Enumerations are implemented as AUTOSAR CompuMethods (category `TEXTTABLE`). Each literal must have a value (integer or hex); auto-numbering is not supported in `artext.py`.

**Syntax:**
```
enum [app|impl] <name>
     [min <value>] [max <value>]
     { <LITERAL> = <value> [, <LITERAL> = <value>]* }
```

Enum literal references use the `:LABEL` prefix in constant values.

**Examples:**
```artext
enum booleanEnum { TRUE = 0, FALSE = 1 }
enum intStatus   { OK = 1, ERROR = -1 }
enum hexStatus   { OK = 0x01, ERROR = 0x02 }
enum myBoolean min 0 max 1 { TRUE = 0, FALSE = 1 }
enum app myAppEnum { A = 0, B = 1 }
```

### Fixed-point

**Keyword:** `fixed`

Represents a linear scaled integer: `physical = slope * raw + bias`.

**Syntax:**
```
fixed [app|impl] <name> slope <double>
      [bias <double>]
      [min <value>] [max <value>]
      [unit <unitRef>]
      [invalidValue <value>]
      [typeEmitter "<string>"]
```

**Examples:**
```artext
fixed myFixed1 slope 1.1 bias 1.0
fixed myFixed2 slope 1.1                // bias defaults to 0.0
fixed myFixed3 slope 0.1 min 0 max 100
```

### Array

**Keyword:** `array`

**Syntax:**
```
array [app|impl] <elementTypeRef>[<length>] <name>
      [typeEmitter "<string>"]
```

**Examples:**
```artext
array myBoolean[8] myArray
array app myInt[0] myIntArray
array impl myIntImpl[4] myImplArray
```

Note: `array impl` creates an `ImplementationDataType`, `array app` creates an `ApplicationArrayDataType`, and bare `array` (default) creates both and generates a `DataTypeMapping`.

### Record

**Keyword:** `record`

**Syntax:**
```
record app|impl <name>
       [typeEmitter "<string>"]
       {
         <typeRef> <fieldName> [, <typeRef> <fieldName>]*
       }
```

Note: Currently `record` requires `app` or `impl` qualifier (bare `record` is not fully supported in `artext.py`).

**Examples:**
```artext
record impl myRecord {
    myIntImpl field1,
    myImplBool field2
}
record app myAppRecord {
    myAppInt field1,
    myAppBool field2
}
```

### Application vs Implementation Flavors

Primitive and composite types support a flavor qualifier placed immediately after the type keyword:

| Qualifier | AUTOSAR type created |
|---|---|
| _(none / `default`)_ | Both `ApplicationPrimitiveDataType` + `ImplementationDataType` with mapping |
| `app` | `ApplicationPrimitiveDataType` / `ApplicationArrayDataType` / `ApplicationRecordDataType` only |
| `impl` | `ImplementationDataType` only |

```artext
int app myAppInt min 0 max 1
int impl myImplInt min 0 max 255
int myDefaultInt min 0 max 100   // creates both + DataTypeMapping
```

---

## Data Constraints

**Keyword:** `dataConstraint`

**Syntax:**
```
dataConstraint <name> {
    rule physical min <value> max <value> [unit <unitRef>]
    rule internal min <value> max <value>
    ...
}
```

**Example:**
```artext
dataConstraint myConstraint {
    rule physical min 3 max 38 unit Units.meter
    rule internal min 8 max 19
}
```

---

## Data Type Mapping Set

**Keyword:** `dataTypeMappingSet`

Maps implementation data types to application data types or mode declaration groups.

**Syntax:**
```
dataTypeMappingSet <name> {
    map <implTypeRef> <appTypeRef>
    map <implTypeRef> <modeGroupRef>
    ...
}
```

**Example:**
```artext
dataTypeMappingSet myMappingSet {
    map myImplementationType1 myApplicationType1
    map myImplementationType2 myApplicationType2
    map myImplementationType3 myModeDeclarationGroup
}
```

---

## Constants

**Keyword:** `const`

**Syntax:**
```
const <typeRef> <name> = <valueSpec>
```

Value specification forms:

| Value type | Form |
|---|---|
| Boolean | `true` or `false` |
| Integer | decimal or hex literal |
| Real | float literal |
| Enum literal | `:LABEL` |
| Constant reference | `<constRef>` |
| Array inline | `<TypeName>{ val, val, ... }` |
| Array fill | `<TypeName> initAll <value>` |
| Record inline | `<TypeName>{ field = val, ... }` |

**Examples:**
```artext
// Primitive constants
const MyBoolean MY_BOOL   = true
const MyInt     MY_INT    = -1
const MyReal    MY_REAL   = 1.0
const MyEnum    MY_LABEL  = :TRUE

// Array constant – explicit values
const MyArray MyArrayConst = MyArray{ true, false }

// Array constant – fill with single value
const MyArray MyArrayConst2 = MyArray initAll true

// Array constant – fill with constant reference
const myArrayArray myConstantArray = myArrayArray initAll myConstant

// Array constant – fill with composite value spec
const myArrayArray myConstantArray2 = myArrayArray
    initAll myArray { true, false }

// Record constant
const MyRecord MY_RECORD = MyRecord{
    MyBooleanField = true,
    MyIntField = 0
}

// Nested record constant
const MyNestedRecord MY_NESTED = MyNestedRecord{
    MyBooleanField = true,
    MyRecordField = MyRecord{
        MyBooleanField = true,
        MyIntField = 0
    }
}
```

---

## Units

**Keyword:** `unitDeclaration`

**Syntax:**
```
unitDeclaration <name>
                [factorSiToUnit <double>]
                [offsetSiToUnit <double>]
                [<physicalDimensionRef>]
```

**Examples:**
```artext
unitDeclaration unit1
unitDeclaration unit2 factorSiToUnit 1.0
unitDeclaration unit3 offsetSiToUnit 2.0
unitDeclaration unit4 aPhysicalDimension
unitDeclaration unit5 factorSiToUnit 3.0 offsetSiToUnit 4.0 aPhysicalDimension
```

Note: In `artext.py` the physical dimension reference is consumed by the `Unit` interpreter but not explicitly linked (the `factorSiToUnit` defaults to `1.0` and `offsetSiToUnit` to `0.0` if omitted).

---

## Physical Dimensions

**Keyword:** `physicalDimension` (note: ODT spells it `physcialDimension` — a typo; both forms exist in examples)

**Syntax:**
```
physicalDimension <name>
                  [currentExp <double>]
                  [lengthExp <double>]
                  [luminousIntensityExp <double>]
                  [massExp <double>]
                  [molarAmountExp <double>]
                  [temperatureExp <double>]
                  [timeExp <double>]
```

**Examples:**
```artext
physicalDimension physicalDimension0
physicalDimension physicalDimension1 currentExp 1.0
physicalDimension physicalDimension2 currentExp 1.0
    lengthExp 2.0
    luminousIntensityExp 3.0
    massExp 4.0
    molarAmountExp 5.0
    temperatureExp 6.0
    timeExp 7.0
```

---

## Mode Groups

**Keyword:** `modeGroup`

Declares an AUTOSAR `ModeDeclarationGroup`. All modes must be specified with values when `onTransitionValue` is used (`EXPLICIT_ORDER`); otherwise all without values (`ALPHABETIC_ORDER`). An `initial` mode is required.

**Syntax:**
```
modeGroup <name>
          initial <modeRef>
          [onTransitionValue <int>]
          {
            <MODE> [= <int>] [, <MODE> [= <int>]]*
          }
```

**Examples:**
```artext
// ALPHABETIC_ORDER — no values, initial required
modeGroup myModeGroup initial STARTUP {
    SHUTDOWN, SLEEP, WAKE_SLEEP, STARTUP, RUN, POST_RUN
}

// EXPLICIT_ORDER — all modes have values, onTransitionValue required
modeGroup myModeGroup2 initial STARTUP onTransitionValue 255 {
    SHUTDOWN = 0, SLEEP = 1, STARTUP = 2, RUN = 3
}
```

---

## Port Interfaces

Interface declarations start with the keyword `interface` followed by the interface type.

### Sender-Receiver Interface

**Syntax:**
```
interface senderReceiver [service] <name> {
    data <typeRef> <name> [queued] [initValue <valueSpec>]
    ...
}
```

**Example:**
```artext
interface senderReceiver service mySRInterface {
    data myBoolean myElement1 queued
    data myInt     myElement2 initValue 23
    data myString  myElement3
}
```

### Client-Server Interface

**Syntax:**
```
interface clientServer [service] <name> {
    error <name> <intValue>
    ...
    operation <name> [possibleErrors <errRef> [, <errRef>]*] {
        in|out|inout <typeRef> <argName> [policy useArgumentType|useArrayBaseType|useVoid]
        ...
    }
    ...
}
```

Application error codes must be in range 1–63.

**Example:**
```artext
interface clientServer service myCSInterface {
    error myErrorA 1
    error myErrorB 2
    operation myOperation possibleErrors myErrorA, myErrorB {
        in    myBoolean myArg1
        inout myInt     myArg2
        out   myString  myArg3 policy useArgumentType
    }
    operation myOperation2 { in myString myArg1 }
}
```

### Parameter Interface

**Syntax:**
```
interface param [service] <name> {
    param <typeRef> <name> [<categoryString>] [initValue <valueSpec>]
    ...
}
```

**Example:**
```artext
interface param service myParamInterface {
    param myBoolean myElement "value" initValue true
}
```

### Mode Switch Interface

**Syntax:**
```
interface modeSwitch [service] <name> {
    mode <modeGroupRef> <prototypeName>
}
```

**Example:**
```artext
interface modeSwitch myModeSwitchInterface {
    mode myModeGroup myModeGroupPrototype
}
```

### Trigger Interface

**Syntax:**
```
interface trigger [service] <name> {
    trigger <name>
    ...
}
```

**Example:**
```artext
interface trigger myTriggerInterface {
    trigger myTrigger1
    trigger myTrigger2
}
```

---

## Software Components

**Keyword:** `component`

**Syntax:**
```
component <type> <name> {
    ports { ... }
    [dataTypeMappings { <ref> ... }]
    [hw <hwRef>]
}
```

Supported component types:

| Keyword | AUTOSAR type |
|---|---|
| `application` | `ApplicationSwComponentType` |
| `service` | `ServiceSwComponentType` |
| `sensorActuator` | `SensorActuatorSwComponentType` |
| `param` | `ParameterSwComponentType` |
| `ecuAbstraction` | `EcuAbstractionSwComponentType` |
| `complexDeviceDriver` | `ComplexDeviceDriverSwComponentType` |

**Examples:**
```artext
component application myComponent {
    ports {
        sender mySenderPort provides mySRInterface
    }
}

component service myService {
    ports {
        server myServerPort provides myCSInterface
    }
}

component sensorActuator mySensorActuator {
    ports {
        sender mySenderPort provides mySRInterface
    }
    hw refSensorHW
}

component param myParamComponent {
    ports {
        param myParamPort provides aParamInterface
    }
    dataTypeMappings {
        myDataTypeMappingSet1
        myDataTypeMappingSet2
    }
}
```

---

## Ports

Ports are declared inside a `ports { }` block within a component.

### Sender Port

Provider port for sender-receiver communication.

**Syntax:**
```
sender <name> provides <srInterfaceRef> [{
    queuedComSpec <dataElementRef>
        [usesEndToEndProtection]
        [handleOutOfRange NONE|IGNORE|SATURATE|DEFAULT|INVALID]
    unqueuedComSpec <dataElementRef>
        [canInvalidate]
        [initValue <valueSpec>]
        [usesEndToEndProtection]
        [handleOutOfRange NONE|IGNORE|SATURATE|DEFAULT|INVALID]
}]
```

**Example:**
```artext
sender mySenderPort provides mySRInterface {
    queuedComSpec   element1
    unqueuedComSpec element2 canInvalidate initValue refConstant
}
```

### Receiver Port

Require port for sender-receiver communication.

**Syntax:**
```
receiver <name> requires <srInterfaceRef> [{
    queuedComSpec <dataElementRef> [{
        queueLength <int>
        [usesEndToEndProtection]
        [handleOutOfRange ...]
    }]
    unqueuedComSpec <dataElementRef> [{
        [aliveTimeOut <double>]
        [resyncTime <double>]
        [handleInvalidType keep|replace]
        [initValue <valueSpec>]
        [enableUpdate true|false]
        [usesEndToEndProtection]
        [handleOutOfRange NONE|IGNORE|SATURATE|DEFAULT|INVALID]
        [handleNeverReceived]
    }]
    ...
}]
```

**Example:**
```artext
receiver myReceiverPort requires mySRInterface {
    queuedComSpec element1 { queueLength 20 }
    queuedComSpec element2 queueLength 20
    unqueuedComSpec element3 aliveTimeOut 5.0 resyncTime 3.9 handleInvalidType keep initValue refConstant
    unqueuedComSpec element4 {
        aliveTimeOut 5.0
        resyncTime 3.9
        handleInvalidType keep
        initValue refConstant
    }
}
```

#### Network Representation (optional addition to comSpecs)

Can be appended to `queuedComSpec` or `unqueuedComSpec`:

```artext
queuedComSpec element2 queueLength 0 handleOutOfRange DEFAULT networkRepresentation {
    implDataType myIntegerImpl
    baseType     myBaseType
    compuMethod  myCompu
    dataConstr   myIntegerDataConstr
}
```

### SenderReceiver Port

Combined require+provide port for sender-receiver.

**Syntax:**
```
senderReceiver <name> requiresAndProvides <srInterfaceRef> [{
    receiverSpecs { <unqueuedComSpec|queuedComSpec declarations> }
    senderSpecs   { <unqueuedComSpec|queuedComSpec declarations> }
}]
```

**Example:**
```artext
senderReceiver mySRPort requiresAndProvides mySRInterface {
    receiverSpecs {
        unqueuedComSpec element1 aliveTimeOut 5.0
    }
    senderSpecs {
        unqueuedComSpec element2 canInvalidate
    }
}
```

### Client Port

Require port for client-server communication.

**Syntax:**
```
client <name> requires <csInterfaceRef> [{
    comSpec <operationRef>
    ...
}]
```

**Example:**
```artext
client myClientPort requires myCSInterface {
    comSpec operation1
    comSpec operation2
}
```

### Server Port

Provider port for client-server communication.

**Syntax:**
```
server <name> provides <csInterfaceRef> [{
    comSpec <operationRef> [queueLength <int>]
    comSpec <operationRef> { queueLength <int> }
    ...
}]
```

**Example:**
```artext
server myServerPort provides myCSInterface {
    comSpec operation1 queueLength 20
    comSpec operation2 { queueLength 10 }
}
```

### ServerClient Port

Combined require+provide port for client-server.

**Syntax:**
```
serverClient <name> requiresAndProvides <csInterfaceRef> [{
    serverSpecs { <comSpec declarations> }
    clientSpecs { <comSpec declarations> }
}]
```

**Example:**
```artext
serverClient mySCPort requiresAndProvides myCSInterface {
    serverSpecs {
        comSpec operation1 queueLength 20
    }
    clientSpecs {
        comSpec operation3
    }
}
```

### Parameter Port

Used for parameter interfaces. Direction determines port type:

| Keyword | Direction | AUTOSAR port |
|---|---|---|
| `param <name> provides <ref>` | P-Port | `PPortPrototype` |
| `param <name> requires <ref>` | R-Port | `RPortPrototype` |
| `param <name> requiresAndProvides <ref>` | PR-Port | `PRPortPrototype` |

**Examples:**
```artext
param myParamPPort           provides        aParamInterface
param myParamRPort           requires        aParamInterface
param myParamPRPort          requiresAndProvides aParamInterface
```

---

## Internal Behavior

**Keyword:** `internalBehavior`

**Syntax:**
```
internalBehavior [supportsMultipleInstantiation] <name> for <componentRef> {
    [exclusiveArea <name>]
    [var ...]
    [instanceParam ...]
    [sharedParam ...]
    [perInstanceMemory ...]
    [arTypedPerInstanceMemory ...]
    [includedDataTypeSet ...]
    [dataTypeMappings { ... }]
    [portAPIOption ...]
    [runnable ...]
}
```

**Example:**
```artext
internalBehavior supportsMultipleInstantiation myBehavior for myComponent {
    exclusiveArea myArea
    var myBoolean implicit myVar
    runnable myRunnable[0.0] {
        timingEvent 0.01
    }
}
```

### Exclusive Areas

**Keyword:** `exclusiveArea`

```artext
exclusiveArea myExclusiveAreaName
```

### Inter-runnable Variables

**Keyword:** `var`

**Syntax:**
```
var <typeRef> [explicit|implicit] <name> [= <valueSpec>|<constRef>]
```

Default communication approach is `implicit`.

**Examples:**
```artext
var myBoolean explicit myVar1
var myBoolean implicit myVar2
var myBoolean myVar3                     // implicit
var myBoolean implicit myVar4 = TRUE_CONST
var myBoolean implicit myVar5 = true
```

### Per-instance Parameters and Shared Parameters

**Keywords:** `instanceParam`, `sharedParam`

**Syntax:**
```
instanceParam <typeRef> <name> [<categoryString>] [initValue <valueSpec>]
sharedParam   <typeRef> <name> [<categoryString>] [initValue <valueSpec>]
```

**Examples:**
```artext
instanceParam myBoolean myParam1 "category1"
sharedParam   myString  myParam2 initValue "myInitValue"
sharedParam   myInt     myParam3
```

### Per-instance Memories

**Keyword:** `perInstanceMemory`

For components with `supportsMultipleInstantiation`. Values are C type strings.

**Syntax:**
```
perInstanceMemory <name> "<cType>" "<typeDefinition>"
```

**Example:**
```artext
perInstanceMemory myInstanceMemory "countrycode_uint16" "uint16"
```

### AR-typed Per-instance Memory

**Keyword:** `arTypedPerInstanceMemory` _(not in original documentation)_

Like `sharedParam` but for AR-typed per-instance memory blocks.

**Syntax:**
```
arTypedPerInstanceMemory <typeRef> <name> [initValue <valueSpec>]
```

**Example:**
```artext
arTypedPerInstanceMemory myInt myMemBlock
arTypedPerInstanceMemory myInt myMemBlock2 initValue 0
```

### Included Data Type Sets

**Keyword:** `includedDataTypeSet` (AUTOSAR 4.0+)

**Syntax:**
```
includedDataTypeSet [literalPrefix "<prefix>"] {
    <typeRef>
    <typeRef>
    ...
}
```

**Example:**
```artext
includedDataTypeSet literalPrefix "myPrefix" {
    myBoolean
    myString
}
includedDataTypeSet {
    myReal
    myFixedPoint
}
```

### Data Type Mappings in Behavior

**Keyword:** `dataTypeMappings`

**Syntax:**
```
dataTypeMappings {
    <mappingSetRef>
    ...
}
```

**Example:**
```artext
dataTypeMappings {
    myDataTypeMappingSet1
    myDataTypeMappingSet2
}
```

### Port API Options

**Keyword:** `portAPIOption`

**Syntax:**
```
portAPIOption [indirectAPI] [enableTakeAddress] <portRef> [{
    <typeRef> <value> [, ...]
}]
```

**Example:**
```artext
portAPIOption enableTakeAddress refToAPort {
    myInteger 100,
    myString "abc",
    myBool true
}
```

---

## Runnables

**Keyword:** `runnable`

**Syntax:**
```
runnable [concurrent] <name> [<minStartInterval>]
         [in <exclusiveAreaRef> [, <exclusiveAreaRef>]*]
         [uses <exclusiveAreaRef> [, <exclusiveAreaRef>]*]
         {
             [symbol "<symbolName>"]
             [<accessPoints>]
             [<rteEvents>]
             [<waitPoints>]
         }
```

The `in` keyword associates exclusive areas that this runnable runs *inside*. The `uses` keyword associates exclusive areas that the runnable enters/leaves via explicit API calls.

**Example:**
```artext
runnable concurrent myRunnable[1.0] in area1, area2 uses area3 {
    symbol "mySymbol"
    timingEvent 0.01 as myTimingEvent
    dataSendPoint mySenderPort.myDataElement as mySendPoint
}
```

### Access Points inside Runnables

#### `paramAccess`

```artext
paramAccess <paramRef> [as <name>]
paramAccess <paramPort>.*
```

#### `dataReadAccess`

Runnable reads from a require port's data element (implicit access).

```artext
dataReadAccess <rPortRef>.<dataElementRef> [as <name>]
dataReadAccess <rPortRef>.*
```

#### `dataReceivePoint`

Runnable receives from a receiver port by argument (explicit copy).

```artext
dataReceivePoint <rPortRef>.<dataElementRef> [as <name>]
dataReceivePoint <rPortRef>.*
```

#### `dataReceivePointByValue`

Runnable receives from a receiver port by value.

```artext
dataReceivePointByValue <rPortRef>.<dataElementRef> [as <name>]
dataReceivePointByValue <rPortRef>.*
```

#### `dataSendPoint`

Runnable sends to a provider port's data element.

```artext
dataSendPoint <pPortRef>.<dataElementRef> [as <name>]
dataSendPoint <pPortRef>.*
```

#### `dataWriteAccess`

Runnable writes to a provider port's data element (implicit access).

```artext
dataWriteAccess <pPortRef>.<dataElementRef> [as <name>]
dataWriteAccess <pPortRef>.*
```

#### `modeAccessPoint`

Runnable reads the current mode from a require port.

```artext
modeAccessPoint <rPortRef>.<modeGroupRef> [as <name>]
modeAccessPoint <rPortRef>.*
```

#### `modeSwitchPoint`

Runnable switches modes on a provider port.

```artext
modeSwitchPoint <pPortRef>.<modeGroupRef> [as <name>]
modeSwitchPoint <pPortRef>.*
```

#### `externalTriggeringPoint`

Runnable triggers an external trigger on a provider port.

```artext
externalTriggeringPoint <pPortRef>.<triggerRef> [as <name>]
externalTriggeringPoint <pPortRef>.*
```

#### `serverCallPoint`

Runnable calls an operation on a client (require) port.

```artext
serverCallPoint asynchronous|synchronous
    [noReturnValueProvided|returnValueProvided]
    <rPortRef>.<operationRef> [as <name>]
serverCallPoint asynchronous <rPortRef>.*
```

The default timeout is `0.0`. The original ODT documents a `timeOut` keyword but the `artext.py` implementation sets timeout to `0` automatically. The `as` rename syntax is supported.

**Example:**
```artext
serverCallPoint asynchronous myClientPort.myOperation as myCallPoint
serverCallPoint synchronous  myClientPort.myOperation2
serverCallPoint asynchronous noReturnValueProvided myClientPort.*
```

### RTE Events inside Runnables

All events support an optional `as <name>` suffix to name the event. If omitted, a name is generated from the runnable and event details.

#### `timingEvent`

Periodic activation.

```artext
timingEvent <periodInSeconds> [as <name>]
```

```artext
timingEvent 0.01 as myTimingEvent
timingEvent 1.0
```

#### `initEvent`

Activated once on initialization.

```artext
initEvent [as <name>]
```

```artext
initEvent as myInitEvent
```

#### `backgroundEvent`

Activated when no other runnable is running.

```artext
backgroundEvent [as <name>]
```

```artext
backgroundEvent as myBgEvent
```

#### `dataReceivedEvent`

Activated when a specific data element is received.

```artext
dataReceivedEvent <rPortRef>.<dataElementRef> [as <name>]
```

```artext
dataReceivedEvent receiverPort.myDataElement as myReceivedEvent
```

#### `dataReceiveErrorEvent`

Activated when data reception fails.

```artext
dataReceiveErrorEvent <rPortRef>.<dataElementRef> [as <name>]
```

#### `dataSendCompletedEvent`

Activated when a data send point completes.

```artext
dataSendCompletedEvent <dataSendPointRef> [as <name>]
```

#### `dataWriteCompletedEvent`

Activated when a data write access completes (AUTOSAR 4.x+).

```artext
dataWriteCompletedEvent <dataWriteAccessRef> [as <name>]
```

#### `operationInvokedEvent`

Activated when a client calls an operation on a server port.

```artext
operationInvokedEvent <pPortRef>.<operationRef> [as <name>]
```

```artext
operationInvokedEvent myServerPort.myOperation as myOpEvent
```

#### `modeSwitchEvent`

Activated on mode entry or exit.

```artext
modeSwitchEvent [entry|exit] <rPortRef>.<modeGroupPrototype>.<modeDeclaration> [as <name>]
```

When neither `entry` nor `exit` is specified, the activation is `ON-ACCESS`.

```artext
modeSwitchEvent entry myRPort.myModeGroup.STARTUP as myModeEvent
modeSwitchEvent exit  myRPort.myModeGroup.SHUTDOWN
```

#### `externalTriggerOccurredEvent`

Activated when an external trigger fires on a require port.

```artext
externalTriggerOccurredEvent <rPortRef>.<triggerRef> [as <name>]
```

#### `asynchronousServerCallReturnsEvent`

Activated when an asynchronous server call returns.

```artext
asynchronousServerCallReturnsEvent <asyncCallPointRef> [as <name>]
```

#### Mode Disabling Dependencies

Any RTE event can have one or more mode disabling conditions appended:

```artext
timingEvent 1.0 as myEvent disabledFor {
    myRPort.myModeGroup.myMode
}

dataReceivedEvent myPort.myElement disabledFor {
    myRPort.myModeGroup.myMode, myRPort.myModeGroup.myOtherMode
}
```

### Wait Points

**Keyword:** `waitPoint`

Defines a blocking wait within a runnable.

**Syntax:**
```
waitPoint <name> timeOut <seconds> for <eventRef> [, <eventRef>]*
```

**Example:**
```artext
waitPoint myWait timeOut 2.0 for refEvent1, refEvent2, refEvent3
```

---

## Implementation

**Keyword:** `implementation`

**Syntax:**
```
implementation <name> for <internalBehaviorRef> {
    language c|cpp|java
    codeDescriptor "<string>"
    [codeGenerator "<string>"]
    [requiredRTEVendor "<string>"]
    [swVersion "<string>"]
    [vendorId <int>]
    [compiler <name> vendor "<string>" version "<string>"]*
}
```

**Example:**
```artext
implementation myImpl for myInternalBehavior {
    language c
    codeDescriptor "src"
    codeGenerator "myGenerator"
    requiredRTEVendor "myRTEVendor"
    swVersion "1.0.0"
    vendorId 1
    compiler myCompiler1 vendor "Vendor1" version "1.0"
    compiler myCompiler2 vendor "Vendor2" version "2.0"
}
```

---

## Compositions

**Keyword:** `composition`

**Syntax:**
```
composition <name> {
    [prototype <componentTypeRef> <prototypeName>]*
    [ports {
        requires <protoRef>.<portRef> [, <protoRef>.<portRef>]* <delegatedPortName>
        provides <protoRef>.<portRef> [, <protoRef>.<portRef>]* <delegatedPortName>
    }]
    [connect <proto1>.<pPort> to <proto2>.<rPort> [as <name>]]*
    [autoConnect <proto1> to <proto2> [usePrefix "<prefix>"]]*
}
```

**Example:**
```artext
composition myComposition {
    prototype myComponent1 proto1
    prototype myComponent2 proto2

    ports {
        provides proto1.senderPort  delegatedSenderPort
        requires proto2.receiverPort delegatedReceiverPort
    }

    connect proto1.senderPort to proto2.receiverPort
    autoConnect proto1 to proto2
    autoConnect proto3 to proto4 usePrefix "myPrefix"
}
```

---

## Annotations

Annotations are placed on the line(s) immediately before the element they annotate.

### `@desc` — Element description

```artext
@desc Here is a single line description
boolean myBoolean

@desc {Here is a multi line description.
The description can span across
multiple lines.}
int myInteger min 8 max 10
```

### `@uuid` — Supply explicit UUID

Overrides the auto-generated UUID derived from the element's fully qualified name.

```artext
@uuid 951dc165-46e0-40d9-8e79-9b35dd952a51
boolean myBooleanType
```

---

## Quick Reference: All Top-level Keywords

| Keyword | Category |
|---|---|
| `package` | File structure |
| `import` | File structure |
| `boolean` | Data type |
| `int` | Data type |
| `real` | Data type |
| `string` | Data type |
| `enum` | Data type |
| `fixed` | Data type |
| `array` | Data type |
| `record` | Data type |
| `dataConstraint` | Data type |
| `dataTypeMappingSet` | Data type |
| `const` | Constant |
| `unitDeclaration` | Unit |
| `physicalDimension` | Physical dimension |
| `modeGroup` | Mode |
| `interface` | Interface |
| `component` | Component |
| `internalBehavior` | Behavior |
| `implementation` | Implementation |
| `composition` | Composition |

## Quick Reference: Interface Type Keywords

| Keyword | AUTOSAR type |
|---|---|
| `interface senderReceiver` | `SenderReceiverInterface` |
| `interface clientServer` | `ClientServerInterface` |
| `interface param` | `ParameterInterface` |
| `interface modeSwitch` | `ModeSwitchInterface` |
| `interface trigger` | `TriggerInterface` |

## Quick Reference: Port Keywords

| Keyword | Direction | AUTOSAR port type |
|---|---|---|
| `sender` | P-Port | `PPortPrototype` + SR comspec |
| `receiver` | R-Port | `RPortPrototype` + SR comspec |
| `senderReceiver` | PR-Port | `PRPortPrototype` + SR comspec |
| `client` | R-Port | `RPortPrototype` + CS comspec |
| `server` | P-Port | `PPortPrototype` + CS comspec |
| `serverClient` | PR-Port | `PRPortPrototype` + CS comspec |
| `param ... provides` | P-Port | `PPortPrototype` |
| `param ... requires` | R-Port | `RPortPrototype` |
| `param ... requiresAndProvides` | PR-Port | `PRPortPrototype` |

## Quick Reference: Runnable Access Point Keywords

| Keyword | Direction | Interface type |
|---|---|---|
| `dataReadAccess` | R-Port read | Sender-Receiver |
| `dataReceivePoint` | R-Port receive by argument | Sender-Receiver |
| `dataReceivePointByValue` | R-Port receive by value | Sender-Receiver |
| `dataSendPoint` | P-Port send | Sender-Receiver |
| `dataWriteAccess` | P-Port write | Sender-Receiver |
| `modeAccessPoint` | R-Port | Mode Switch |
| `modeSwitchPoint` | P-Port | Mode Switch |
| `externalTriggeringPoint` | P-Port | Trigger |
| `serverCallPoint` | R-Port | Client-Server |
| `paramAccess` | Any | Parameter |

## Quick Reference: RTE Event Keywords

| Keyword | Trigger condition |
|---|---|
| `timingEvent` | Periodic timer |
| `initEvent` | Component initialization |
| `backgroundEvent` | Idle (no other runnable active) |
| `dataReceivedEvent` | Data element received on R-Port |
| `dataReceiveErrorEvent` | Error receiving data on R-Port |
| `dataSendCompletedEvent` | Data send point transmission complete |
| `dataWriteCompletedEvent` | Data write access complete (AUTOSAR 4.x) |
| `operationInvokedEvent` | Client calls operation on server P-Port |
| `modeSwitchEvent` | Mode entry, exit, or access |
| `externalTriggerOccurredEvent` | External trigger fires on R-Port |
| `asynchronousServerCallReturnsEvent` | Async server call returns |
