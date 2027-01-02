#include <PiPei.h>

#include <Library/ArmMmuLib.h>
#include <Library/BaseLib.h>
#include <Library/DebugLib.h>
#include <libfdt.h>
#include <Library/HobLib.h>
#include <Library/PcdLib.h>

#include <Configuration/DeviceMemoryMap.h>
#include <Library/DandelionMemoryMapCore.h>

VOID
BuildMemoryTypeInformationHob (
  VOID
  );

STATIC
EFI_STATUS
GetCellCount (
  IN CONST VOID  *Fdt,
  IN INT32       NodeOffset,
  IN CONST CHAR8 *PropertyName,
  IN UINT32      DefaultValue,
  OUT UINT32     *CellCount
  )
{
  CONST UINT32 *Property;
  INT32 Length;
  UINT32 Value;

  Property = fdt_getprop (Fdt, NodeOffset, PropertyName, &Length);
  if (Property == NULL) {
    *CellCount = DefaultValue;
    return EFI_SUCCESS;
  }
  if (Length != (INT32)sizeof (UINT32)) {
    return EFI_COMPROMISED_DATA;
  }

  Value = fdt32_to_cpu (*Property);
  if ((Value == 0U) || (Value > 2U)) {
    return EFI_UNSUPPORTED;
  }
  *CellCount = Value;
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
ReadFdtCells (
  IN CONST UINT32 *Cells,
  IN UINT32       CellCount,
  OUT UINT64      *Value
  )
{
  if ((Cells == NULL) || (Value == NULL) ||
      ((CellCount != 1U) && (CellCount != 2U))) {
    return EFI_INVALID_PARAMETER;
  }

  if (CellCount == 1U) {
    *Value = fdt32_to_cpu (Cells[0]);
  } else {
    *Value = LShiftU64 (fdt32_to_cpu (Cells[0]), 32) | fdt32_to_cpu (Cells[1]);
  }
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
BuildDandelionMemoryRegions (
  OUT DANDELION_MEMORY_REGION *Regions,
  OUT UINTN                   *RegionCount
  )
{
  PARM_MEMORY_REGION_DESCRIPTOR_EX Descriptor;
  UINTN Count;
  UINT64 RamBase;
  UINT64 RamSize;
  UINT64 RamEnd;
  UINT64 DescriptorEnd;

  if ((Regions == NULL) || (RegionCount == NULL)) {
    return EFI_INVALID_PARAMETER;
  }

  Count = 0U;
  RamBase = PcdGet64 (PcdSystemMemoryBase);
  RamSize = PcdGet64 (PcdSystemMemorySize);
  if ((RamSize == 0U) || (RamBase > (MAX_UINT64 - RamSize))) {
    return EFI_COMPROMISED_DATA;
  }
  RamEnd = RamBase + RamSize;
  Descriptor = gDeviceMemoryDescriptorEx;
  while (Descriptor->Length != 0U) {
    if (Descriptor->Address > (MAX_UINT64 - Descriptor->Length)) {
      return EFI_COMPROMISED_DATA;
    }
    DescriptorEnd = Descriptor->Address + Descriptor->Length;
    if ((DescriptorEnd > RamBase) && (Descriptor->Address < RamEnd)) {
      if ((Descriptor->ResourceType != EFI_RESOURCE_SYSTEM_MEMORY) &&
          (Descriptor->ResourceType != EFI_RESOURCE_MEMORY_RESERVED)) {
        return EFI_COMPROMISED_DATA;
      }
      if ((Descriptor->HobOption == HobOnlyNoCacheSetting) &&
          (Descriptor->ResourceType != EFI_RESOURCE_MEMORY_RESERVED)) {
        return EFI_COMPROMISED_DATA;
      }
    }
    if (Count >= MAX_ARM_MEMORY_REGION_DESCRIPTOR_COUNT) {
      return EFI_OUT_OF_RESOURCES;
    }
    Regions[Count].Base = Descriptor->Address;
    Regions[Count].Length = Descriptor->Length;
    Regions[Count].Reserved =
      (Descriptor->ResourceType == EFI_RESOURCE_MEMORY_RESERVED) ? 1U : 0U;
    Regions[Count].NoMap =
      (Descriptor->HobOption == HobOnlyNoCacheSetting) ? 1U : 0U;
    ++Count;
    ++Descriptor;
  }

  *RegionCount = Count;
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
ValidateReservedRange (
  IN CONST DANDELION_MEMORY_REGION *Regions,
  IN UINTN                         RegionCount,
  IN UINT64                        MemoryBase,
  IN UINT64                        MemoryEnd,
  IN UINT64                        RangeBase,
  IN UINT64                        RangeSize,
  IN BOOLEAN                       RequireNoMap,
  IN CONST CHAR8                   *Source,
  IN CONST CHAR8                   *NodeName
  )
{
  UINT64 RangeEnd;
  UINT64 RegionEnd;
  DANDELION_MEMORY_MAP_STATUS MapStatus;
  UINTN Index;

  if ((RangeSize == 0U) || (RangeBase > (MAX_UINT64 - RangeSize))) {
    return EFI_COMPROMISED_DATA;
  }
  RangeEnd = RangeBase + RangeSize;
  if ((RangeBase < MemoryBase) || (RangeEnd > MemoryEnd)) {
    DEBUG ((DEBUG_ERROR,
      "DandelionMemoryMap: FDT reservation outside DRAM: 0x%lx + 0x%lx\n",
      RangeBase, RangeSize));
    return EFI_SECURITY_VIOLATION;
  }

  MapStatus = DandelionMemoryRangeIsReserved (
                Regions, RegionCount, RangeBase, RangeSize);
  if (MapStatus != DandelionMemoryMapStatusOk) {
    DEBUG ((DEBUG_ERROR,
      "DandelionMemoryMap: reservation source=%a node=%a range=0x%lx+0x%lx status=%u\n",
      Source, (NodeName != NULL) ? NodeName : "<none>",
      RangeBase, RangeSize, (UINT32)MapStatus));
    for (Index = 0U; Index < RegionCount; ++Index) {
      if ((Regions[Index].Length == 0U) ||
          (Regions[Index].Base > (MAX_UINT64 - Regions[Index].Length))) {
        continue;
      }
      RegionEnd = Regions[Index].Base + Regions[Index].Length;
      if ((RegionEnd > RangeBase) &&
          (Regions[Index].Base < RangeEnd)) {
        DEBUG ((DEBUG_ERROR,
          "DandelionMemoryMap: overlap descriptor[%u] 0x%lx+0x%lx reserved=%u no-map=%u\n",
          (UINT32)Index, Regions[Index].Base, Regions[Index].Length,
          Regions[Index].Reserved, Regions[Index].NoMap));
      }
    }
    return EFI_SECURITY_VIOLATION;
  }
  if (RequireNoMap) {
    MapStatus = DandelionMemoryRangeIsNoMap (
                  Regions, RegionCount, RangeBase, RangeSize);
    if (MapStatus != DandelionMemoryMapStatusOk) {
      DEBUG ((DEBUG_ERROR,
        "DandelionMemoryMap: FDT no-map reservation is still mapped: 0x%lx + 0x%lx (status %u)\n",
        RangeBase, RangeSize, (UINT32)MapStatus));
      return EFI_SECURITY_VIOLATION;
    }
  }
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
ValidateFdtMemory (
  IN CONST VOID                   *Fdt,
  IN CONST DANDELION_MEMORY_REGION *Regions,
  IN UINTN                        RegionCount,
  OUT UINT64                      *MemoryBase,
  OUT UINT64                      *MemorySize
  )
{
  INT32 RootNode;
  INT32 MemoryNode;
  INT32 SecondMemoryNode;
  INT32 Length;
  UINT32 AddressCells;
  UINT32 SizeCells;
  UINT32 TupleCells;
  UINT32 TupleBytes;
  CONST UINT32 *Reg;
  UINT64 FdtBase;
  UINT64 FdtSize;
  UINT64 ExpectedBase;
  UINT64 ExpectedSize;
  DANDELION_MEMORY_MAP_STATUS MapStatus;
  EFI_STATUS Status;

  RootNode = fdt_path_offset (Fdt, "/");
  if (RootNode < 0) {
    return EFI_COMPROMISED_DATA;
  }
  Status = GetCellCount (Fdt, RootNode, "#address-cells", 2U, &AddressCells);
  if (EFI_ERROR (Status)) {
    return Status;
  }
  Status = GetCellCount (Fdt, RootNode, "#size-cells", 1U, &SizeCells);
  if (EFI_ERROR (Status)) {
    return Status;
  }

  MemoryNode = fdt_node_offset_by_prop_value (
                 Fdt, -1, "device_type", "memory", (INT32)sizeof ("memory"));
  if (MemoryNode < 0) {
    return EFI_NOT_FOUND;
  }
  SecondMemoryNode = fdt_node_offset_by_prop_value (
                       Fdt, MemoryNode, "device_type", "memory",
                       (INT32)sizeof ("memory"));
  if (SecondMemoryNode >= 0) {
    return EFI_UNSUPPORTED;
  }

  Reg = fdt_getprop (Fdt, MemoryNode, "reg", &Length);
  TupleCells = AddressCells + SizeCells;
  TupleBytes = TupleCells * sizeof (UINT32);
  if ((Reg == NULL) || (Length != (INT32)TupleBytes)) {
    return EFI_UNSUPPORTED;
  }

  Status = ReadFdtCells (Reg, AddressCells, &FdtBase);
  if (EFI_ERROR (Status)) {
    return Status;
  }
  Status = ReadFdtCells (Reg + AddressCells, SizeCells, &FdtSize);
  if (EFI_ERROR (Status)) {
    return Status;
  }

  ExpectedBase = PcdGet64 (PcdSystemMemoryBase);
  ExpectedSize = PcdGet64 (PcdSystemMemorySize);
  if ((FdtBase != ExpectedBase) || (FdtSize != ExpectedSize) ||
      (FdtSize == 0U) || (FdtBase > (MAX_UINT64 - FdtSize))) {
    DEBUG ((DEBUG_ERROR,
      "DandelionMemoryMap: FDT RAM 0x%lx + 0x%lx differs from platform map 0x%lx + 0x%lx\n",
      FdtBase, FdtSize, ExpectedBase, ExpectedSize));
    return EFI_SECURITY_VIOLATION;
  }

  MapStatus = DandelionMemoryMapValidate (
                Regions, RegionCount, FdtBase, FdtSize);
  if (MapStatus != DandelionMemoryMapStatusOk) {
    DEBUG ((DEBUG_ERROR,
      "DandelionMemoryMap: static descriptor map is not contiguous (status %u)\n",
      (UINT32)MapStatus));
    return EFI_COMPROMISED_DATA;
  }

  *MemoryBase = FdtBase;
  *MemorySize = FdtSize;
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
ValidateDynamicReservationRequest (
  IN CONST VOID  *Fdt,
  IN INT32       ChildNode,
  IN UINT32      AddressCells,
  IN UINT32      SizeCells
  )
{
  CONST UINT32 *SizeProperty;
  CONST UINT32 *AlignmentProperty;
  CONST UINT32 *AllocRanges;
  INT32 Length;
  UINT32 TupleCells;
  UINT32 TupleBytes;
  UINTN Offset;
  UINT64 RequestedSize;
  UINT64 Alignment;
  UINT64 RangeBase;
  UINT64 RangeSize;
  EFI_STATUS Status;

  SizeProperty = fdt_getprop (Fdt, ChildNode, "size", &Length);
  if ((SizeProperty == NULL) ||
      (Length != (INT32)(SizeCells * sizeof (UINT32)))) {
    return EFI_COMPROMISED_DATA;
  }
  Status = ReadFdtCells (SizeProperty, SizeCells, &RequestedSize);
  if (EFI_ERROR (Status) || (RequestedSize == 0U)) {
    return EFI_COMPROMISED_DATA;
  }

  AlignmentProperty = fdt_getprop (Fdt, ChildNode, "alignment", &Length);
  if (AlignmentProperty != NULL) {
    if (Length != (INT32)(SizeCells * sizeof (UINT32))) {
      return EFI_COMPROMISED_DATA;
    }
    Status = ReadFdtCells (AlignmentProperty, SizeCells, &Alignment);
    if (EFI_ERROR (Status) || (Alignment == 0U) ||
        ((Alignment & (Alignment - 1U)) != 0U)) {
      return EFI_COMPROMISED_DATA;
    }
  }

  AllocRanges = fdt_getprop (Fdt, ChildNode, "alloc-ranges", &Length);
  if (AllocRanges == NULL) {
    return EFI_SUCCESS;
  }

  TupleCells = AddressCells + SizeCells;
  TupleBytes = TupleCells * sizeof (UINT32);
  if ((Length <= 0) || ((Length % (INT32)TupleBytes) != 0)) {
    return EFI_COMPROMISED_DATA;
  }

  for (Offset = 0U; Offset < (UINTN)Length; Offset += TupleBytes) {
    Status = ReadFdtCells (
               (CONST UINT32 *)((CONST UINT8 *)AllocRanges + Offset),
               AddressCells, &RangeBase);
    if (EFI_ERROR (Status)) {
      return Status;
    }
    Status = ReadFdtCells (
               (CONST UINT32 *)((CONST UINT8 *)AllocRanges + Offset) +
                 AddressCells,
               SizeCells, &RangeSize);
    if (EFI_ERROR (Status) || (RangeSize == 0U) ||
        (RangeBase > (MAX_UINT64 - RangeSize)) ||
        (RequestedSize > RangeSize)) {
      return EFI_COMPROMISED_DATA;
    }
  }

  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
ValidateFdtReservedMemory (
  IN CONST VOID                   *Fdt,
  IN CONST DANDELION_MEMORY_REGION *Regions,
  IN UINTN                        RegionCount,
  IN UINT64                       MemoryBase,
  IN UINT64                       MemorySize
  )
{
  INT32 RootNode;
  INT32 ReservedNode;
  INT32 ChildNode;
  INT32 Length;
  INT32 StatusLength;
  UINT32 AddressCells;
  UINT32 SizeCells;
  UINT32 TupleCells;
  UINT32 TupleBytes;
  UINTN DynamicCount;
  CONST UINT32 *Reg;
  CONST VOID *SizeProperty;
  CONST VOID *NoMapProperty;
  CONST CHAR8 *StatusProperty;
  INT32 NoMapLength;
  BOOLEAN RequireNoMap;
  UINT64 Base;
  UINT64 Size;
  UINT64 MemoryEnd;
  UINTN Offset;
  EFI_STATUS Status;

  RootNode = fdt_path_offset (Fdt, "/");
  if (RootNode < 0) {
    return EFI_COMPROMISED_DATA;
  }
  Status = GetCellCount (Fdt, RootNode, "#address-cells", 2U, &AddressCells);
  if (EFI_ERROR (Status)) {
    return Status;
  }
  Status = GetCellCount (Fdt, RootNode, "#size-cells", 1U, &SizeCells);
  if (EFI_ERROR (Status)) {
    return Status;
  }

  ReservedNode = fdt_path_offset (Fdt, "/reserved-memory");
  if (ReservedNode < 0) {
    return EFI_NOT_FOUND;
  }

  Status = GetCellCount (Fdt, ReservedNode, "#address-cells", AddressCells, &AddressCells);
  if (EFI_ERROR (Status)) {
    return Status;
  }
  Status = GetCellCount (Fdt, ReservedNode, "#size-cells", SizeCells, &SizeCells);
  if (EFI_ERROR (Status)) {
    return Status;
  }
  TupleCells = AddressCells + SizeCells;
  TupleBytes = TupleCells * sizeof (UINT32);
  MemoryEnd = MemoryBase + MemorySize;
  DynamicCount = 0U;

  for (ChildNode = fdt_first_subnode (Fdt, ReservedNode);
       ChildNode >= 0;
       ChildNode = fdt_next_subnode (Fdt, ChildNode)) {
    Reg = fdt_getprop (Fdt, ChildNode, "reg", &Length);
    if (Reg != NULL) {
      NoMapProperty = fdt_getprop (Fdt, ChildNode, "no-map", &NoMapLength);
      RequireNoMap = (NoMapProperty != NULL) ? TRUE : FALSE;
      if ((Length <= 0) || ((Length % (INT32)TupleBytes) != 0)) {
        return EFI_COMPROMISED_DATA;
      }
      for (Offset = 0U; Offset < (UINTN)Length; Offset += TupleBytes) {
        Status = ReadFdtCells (
                   (CONST UINT32 *)((CONST UINT8 *)Reg + Offset),
                   AddressCells, &Base);
        if (EFI_ERROR (Status)) {
          return Status;
        }
        Status = ReadFdtCells (
                   (CONST UINT32 *)((CONST UINT8 *)Reg + Offset) + AddressCells,
                   SizeCells, &Size);
        if (EFI_ERROR (Status)) {
          return Status;
        }
        Status = ValidateReservedRange (
                   Regions, RegionCount, MemoryBase, MemoryEnd, Base, Size,
                   RequireNoMap, "reserved-memory/reg",
                   fdt_get_name (Fdt, ChildNode, NULL));
        if (EFI_ERROR (Status)) {
          return Status;
        }
      }
      continue;
    }

    StatusProperty = fdt_getprop (Fdt, ChildNode, "status", &StatusLength);
    if ((StatusProperty != NULL) &&
        (StatusLength >= (INT32)sizeof ("disabled")) &&
        (AsciiStrCmp (StatusProperty, "disabled") == 0)) {
      continue;
    }

    SizeProperty = fdt_getprop (Fdt, ChildNode, "size", &Length);
    {
      CONST VOID *AllocRangesProperty;

      AllocRangesProperty = fdt_getprop (
                              Fdt, ChildNode, "alloc-ranges", &StatusLength);
      if ((SizeProperty != NULL) || (AllocRangesProperty != NULL)) {
        Status = ValidateDynamicReservationRequest (
                   Fdt, ChildNode, AddressCells, SizeCells);
        if (EFI_ERROR (Status)) {
          DEBUG ((DEBUG_ERROR,
            "DandelionMemoryMap: malformed dynamic reserved-memory request (node %a)\\n",
            fdt_get_name (Fdt, ChildNode, NULL)));
          return Status;
        }
        ++DynamicCount;
      }
    }
  }

  if (DynamicCount != 0U) {
    DEBUG ((DEBUG_ERROR,
      "DandelionMemoryMap: %u enabled dynamic reserved-memory requests have no fixed reg; refusing to publish an incomplete RAM map\\n",
      (UINT32)DynamicCount));
    //
    // A size/alloc-ranges request is a dynamic allocation description.
    // Linux resolves these through its reserved-memory allocator; this does
    // not prove that LK/BootShim allocated the same physical address.
    // The target UEFI handoff contract has not established whether these
    // shared-memory requests are already owned by firmware or secure services.
    // Do not guess an address or silently treat an unresolved request as free.
    // Support requires evidence for each compatible and its handoff ownership.
    //
    return EFI_UNSUPPORTED;
  }
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
ValidateFdtReservations (
  IN CONST VOID *Fdt
  )
{
  DANDELION_MEMORY_REGION Regions[MAX_ARM_MEMORY_REGION_DESCRIPTOR_COUNT];
  UINTN RegionCount;
  UINT64 MemoryBase;
  UINT64 MemorySize;
  UINT64 MemoryEnd;
  UINT64 Base;
  UINT64 Size;
  UINT64 ClipBase;
  UINT64 ClipEnd;
  uint64_t FdtReserveBase;
  uint64_t FdtReserveSize;
  INTN EntryCount;
  INTN EntryIndex;
  INTN Result;
  EFI_STATUS Status;

  if ((Fdt == NULL) || (fdt_check_header (Fdt) != 0)) {
    return EFI_COMPROMISED_DATA;
  }

  Status = BuildDandelionMemoryRegions (Regions, &RegionCount);
  if (EFI_ERROR (Status)) {
    return Status;
  }

  Status = ValidateFdtMemory (
             Fdt, Regions, RegionCount, &MemoryBase, &MemorySize);
  if (EFI_ERROR (Status)) {
    return Status;
  }

  Status = ValidateFdtReservedMemory (
             Fdt, Regions, RegionCount, MemoryBase, MemorySize);
  if (EFI_ERROR (Status)) {
    return Status;
  }

  MemoryEnd = MemoryBase + MemorySize;
  EntryCount = fdt_num_mem_rsv (Fdt);
  if (EntryCount < 0) {
    return EFI_COMPROMISED_DATA;
  }
  for (EntryIndex = 0; EntryIndex < EntryCount; ++EntryIndex) {
    Result = fdt_get_mem_rsv (Fdt, EntryIndex, &FdtReserveBase, &FdtReserveSize);
    if (Result != 0) {
      return EFI_COMPROMISED_DATA;
    }
    Base = (UINT64)FdtReserveBase;
    Size = (UINT64)FdtReserveSize;
    if ((Size == 0U) || (Base > (MAX_UINT64 - Size))) {
      return EFI_COMPROMISED_DATA;
    }

    ClipBase = MAX (Base, MemoryBase);
    ClipEnd = MIN (Base + Size, MemoryEnd);
    if (ClipEnd <= ClipBase) {
      continue;
    }

    Status = ValidateReservedRange (
               Regions, RegionCount, MemoryBase, MemoryEnd,
               ClipBase, ClipEnd - ClipBase, FALSE,
               "fdt-memreserve", "memreserve");
    if (EFI_ERROR (Status)) {
      return Status;
    }
  }

  DEBUG ((DEBUG_INFO,
    "DandelionMemoryMap: validated FDT RAM 0x%lx-0x%lx and fixed reservations\n",
    MemoryBase, MemoryEnd));
  return EFI_SUCCESS;
}

STATIC
EFI_STATUS
InitMmu (
  IN ARM_MEMORY_REGION_DESCRIPTOR *MemoryTable
  )
{
  VOID *TranslationTableBase;
  UINTN TranslationTableSize;
  RETURN_STATUS Status;

  Status = ArmConfigureMmu (
             MemoryTable, &TranslationTableBase, &TranslationTableSize);
  if (EFI_ERROR (Status)) {
    DEBUG ((EFI_D_ERROR, "Error: Failed to enable MMU: %r\n", Status));
    return (EFI_STATUS)Status;
  }
  return EFI_SUCCESS;
}

STATIC
VOID
AddHob (
  IN PARM_MEMORY_REGION_DESCRIPTOR_EX Descriptor
  )
{
  BuildResourceDescriptorHob (
    Descriptor->ResourceType,
    Descriptor->ResourceAttribute,
    Descriptor->Address,
    Descriptor->Length
    );

  if ((Descriptor->ResourceType == EFI_RESOURCE_SYSTEM_MEMORY) ||
      (Descriptor->MemoryType == EfiRuntimeServicesData)) {
    BuildMemoryAllocationHob (
      Descriptor->Address,
      Descriptor->Length,
      Descriptor->MemoryType
      );
  }
}

EFI_STATUS
EFIAPI
MemoryPeim (
  IN EFI_PHYSICAL_ADDRESS UefiMemoryBase,
  IN UINT64               UefiMemorySize,
  IN CONST VOID           *FdtBlob
  )
{
  PARM_MEMORY_REGION_DESCRIPTOR_EX Descriptor;
  ARM_MEMORY_REGION_DESCRIPTOR MemoryDescriptor[MAX_ARM_MEMORY_REGION_DESCRIPTOR_COUNT];
  UINTN Index;
  EFI_STATUS Status;

  (VOID)UefiMemoryBase;
  (VOID)UefiMemorySize;

  Status = ValidateFdtReservations (FdtBlob);
  if (EFI_ERROR (Status)) {
    DEBUG ((DEBUG_ERROR, "DandelionMemoryMap: FDT/map validation failed: %r\n", Status));
    return Status;
  }

  Descriptor = gDeviceMemoryDescriptorEx;
  Index = 0U;
  while (Descriptor->Length != 0U) {
    switch (Descriptor->HobOption) {
      case AddMem:
      case AddDev:
      case HobOnlyNoCacheSetting:
        AddHob (Descriptor);
        break;
      case NoHob:
      default:
        goto UpdateMmuTable;
    }

    if (Descriptor->HobOption == HobOnlyNoCacheSetting) {
      ++Descriptor;
      continue;
    }

UpdateMmuTable:
    if (Index >= MAX_ARM_MEMORY_REGION_DESCRIPTOR_COUNT) {
      return EFI_OUT_OF_RESOURCES;
    }
    MemoryDescriptor[Index].PhysicalBase = Descriptor->Address;
    MemoryDescriptor[Index].VirtualBase = Descriptor->Address;
    MemoryDescriptor[Index].Length = Descriptor->Length;
    MemoryDescriptor[Index].Attributes = Descriptor->ArmAttributes;
    ++Index;
    ++Descriptor;
  }

  if (Index >= MAX_ARM_MEMORY_REGION_DESCRIPTOR_COUNT) {
    return EFI_OUT_OF_RESOURCES;
  }
  MemoryDescriptor[Index].PhysicalBase = 0U;
  MemoryDescriptor[Index].VirtualBase = 0U;
  MemoryDescriptor[Index].Length = 0U;
  MemoryDescriptor[Index].Attributes = 0U;

  DEBUG ((EFI_D_INFO, "Configure MMU In\n"));
  Status = InitMmu (MemoryDescriptor);
  if (EFI_ERROR (Status)) {
    return Status;
  }
  DEBUG ((EFI_D_INFO, "Configure MMU Out\n"));

  if (FeaturePcdGet (PcdPrePiProduceMemoryTypeInformationHob)) {
    BuildMemoryTypeInformationHob ();
  }
  return EFI_SUCCESS;
}
