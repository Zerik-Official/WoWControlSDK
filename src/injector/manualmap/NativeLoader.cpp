#include "ManualMapInternal.h"
#include "NtdllSymbolTable.h"
#include <cstring>
#include <vector>

namespace manualmap {

namespace {

const BYTE modernPattern[] = { 0x53, 0x56, 0x57, 0x8D, 0x45, 0xF8, 0x8B, 0xFA };
const BYTE win81Pattern[] = { 0x53, 0x56, 0x57, 0x8B, 0xDA, 0x8B, 0xF9, 0x50 };
const BYTE legacyPattern[] = { 0x8B, 0xFF, 0x55, 0x8B, 0xEC, 0x51, 0x51, 0x53, 0x57, 0x8B, 0x7D, 0x08, 0x8D };
const BYTE tlsPattern[] = { 0x33, 0xF6, 0x85, 0xC0, 0x79, 0x03 };
const BYTE tlsPatternRs4[] = { 0x8B, 0xC1, 0x8D, 0x4D, 0xAC, 0x51 };
const BYTE tlsPatternRs3[] = { 0x8B, 0xC1, 0x8D, 0x4D, 0xBC, 0x51 };

struct SymbolInfo
{
    ULONG SizeOfStruct;
    ULONG TypeIndex;
    ULONG64 Reserved[2];
    ULONG Index;
    ULONG Size;
    ULONG64 ModBase;
    ULONG Flags;
    ULONG64 Value;
    ULONG64 Address;
    ULONG Register;
    ULONG Scope;
    ULONG Tag;
    ULONG NameLen;
    ULONG MaxNameLen;
    CHAR Name[1];
};

typedef BOOL (WINAPI* SymSetOptionsFn)(DWORD);
typedef BOOL (WINAPI* SymInitializeFn)(HANDLE, LPCSTR, BOOL);
typedef DWORD64 (WINAPI* SymLoadModuleExFn)(HANDLE, HANDLE, LPCSTR, LPCSTR, DWORD64, DWORD, PVOID, DWORD);
typedef BOOL (WINAPI* SymUnloadModule64Fn)(HANDLE, DWORD64);
typedef BOOL (WINAPI* SymFromNameFn)(HANDLE, LPCSTR, SymbolInfo*);

const BYTE* findPattern(const BYTE* start, SIZE_T size, const BYTE* pattern, SIZE_T patternSize)
{
    if (size < patternSize)
        return nullptr;
    for (SIZE_T i = 0; i <= size - patternSize; ++i)
    {
        bool match = true;
        for (SIZE_T j = 0; j < patternSize; ++j)
        {
            if (start[i + j] != pattern[j])
            {
                match = false;
                break;
            }
        }
        if (match)
            return start + i;
    }
    return nullptr;
}

bool getNtdllTextRange(BYTE** text, SIZE_T* size)
{
    HMODULE ntdll = GetModuleHandleA("ntdll.dll");
    if (ntdll == nullptr)
        return false;

    BYTE* image = (BYTE*)ntdll;
    IMAGE_DOS_HEADER* dos = (IMAGE_DOS_HEADER*)image;
    if (dos->e_magic != IMAGE_DOS_SIGNATURE || dos->e_lfanew <= 0)
        return false;

    IMAGE_NT_HEADERS32* nt = (IMAGE_NT_HEADERS32*)(image + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE || nt->FileHeader.Machine != IMAGE_FILE_MACHINE_I386)
        return false;

    IMAGE_SECTION_HEADER* section = IMAGE_FIRST_SECTION(nt);
    for (WORD i = 0; i < nt->FileHeader.NumberOfSections; ++i, ++section)
    {
        if (strncmp((const char*)section->Name, ".text", 5) == 0)
        {
            *text = image + section->VirtualAddress;
            *size = section->Misc.VirtualSize != 0 ? section->Misc.VirtualSize : section->SizeOfRawData;
            return *size != 0;
        }
    }
    return false;
}

bool getCodeView(GUID* guid, DWORD* age)
{
    HMODULE ntdll = GetModuleHandleA("ntdll.dll");
    if (ntdll == nullptr)
        return false;

    BYTE* image = (BYTE*)ntdll;
    IMAGE_DOS_HEADER* dos = (IMAGE_DOS_HEADER*)image;
    if (dos->e_magic != IMAGE_DOS_SIGNATURE || dos->e_lfanew <= 0)
        return false;

    IMAGE_NT_HEADERS32* nt = (IMAGE_NT_HEADERS32*)(image + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE)
        return false;

    IMAGE_DATA_DIRECTORY directory = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_DEBUG];
    if (directory.VirtualAddress == 0 || directory.Size < sizeof(IMAGE_DEBUG_DIRECTORY))
        return false;

    IMAGE_DEBUG_DIRECTORY* debug = (IMAGE_DEBUG_DIRECTORY*)(image + directory.VirtualAddress);
    DWORD count = directory.Size / sizeof(IMAGE_DEBUG_DIRECTORY);
    for (DWORD i = 0; i < count; ++i)
    {
        if (debug[i].Type != IMAGE_DEBUG_TYPE_CODEVIEW || debug[i].AddressOfRawData == 0)
            continue;
        BYTE* record = image + debug[i].AddressOfRawData;
        if (memcmp(record, "RSDS", 4) != 0)
            continue;
        memcpy(guid, record + 4, sizeof(GUID));
        *age = *(DWORD*)(record + 20);
        return true;
    }
    return false;
}

bool findByTable(const GUID& guid, DWORD age, DWORD* tlsRva, DWORD* invertedRva)
{
    for (const NtdllSymbolEntry& entry : ntdllSymbolTable)
    {
        if (entry.age != age || !IsEqualGUID(entry.guid, guid))
            continue;
        *tlsRva = entry.handleTlsDataRva;
        *invertedRva = entry.insertInvertedFunctionTableRva;
        return true;
    }
    return false;
}

DWORD rvaFromSymbol(SymFromNameFn symFromName, HANDLE process, DWORD64 base, const char* name)
{
    std::vector<BYTE> buffer(sizeof(SymbolInfo) + 256, 0);
    SymbolInfo* info = (SymbolInfo*)buffer.data();
    info->SizeOfStruct = 88;
    info->MaxNameLen = 256;
    if (!symFromName(process, name, info) || info->ModBase != base)
        return 0;
    return (DWORD)(info->Address - base);
}

bool findByPdb(DWORD* tlsRva, DWORD* invertedRva)
{
    char symbolPath[MAX_PATH] = {};
    if (GetEnvironmentVariableA("_NT_SYMBOL_PATH", symbolPath, MAX_PATH) == 0)
        return false;

    HMODULE dbghelp = LoadLibraryA("dbghelp.dll");
    if (dbghelp == nullptr)
        return false;

    SymSetOptionsFn setOptions = (SymSetOptionsFn)GetProcAddress(dbghelp, "SymSetOptions");
    SymInitializeFn initialize = (SymInitializeFn)GetProcAddress(dbghelp, "SymInitialize");
    SymLoadModuleExFn loadModule = (SymLoadModuleExFn)GetProcAddress(dbghelp, "SymLoadModuleEx");
    SymUnloadModule64Fn unloadModule = (SymUnloadModule64Fn)GetProcAddress(dbghelp, "SymUnloadModule64");
    SymFromNameFn fromName = (SymFromNameFn)GetProcAddress(dbghelp, "SymFromName");
    if (setOptions == nullptr || initialize == nullptr || loadModule == nullptr ||
        unloadModule == nullptr || fromName == nullptr)
    {
        FreeLibrary(dbghelp);
        return false;
    }

    HMODULE ntdll = GetModuleHandleA("ntdll.dll");
    char imagePath[MAX_PATH] = {};
    if (ntdll == nullptr || GetModuleFileNameA(ntdll, imagePath, MAX_PATH) == 0)
    {
        FreeLibrary(dbghelp);
        return false;
    }

    HANDLE process = GetCurrentProcess();
    setOptions(0x2 | 0x4 | 0x400);
    if (!initialize(process, symbolPath, FALSE))
    {
        FreeLibrary(dbghelp);
        return false;
    }

    DWORD64 base = loadModule(process, nullptr, imagePath, nullptr, (DWORD64)ntdll, 0, nullptr, 0);
    DWORD tls = 0;
    DWORD inverted = 0;
    if (base != 0)
    {
        tls = rvaFromSymbol(fromName, process, base, "LdrpHandleTlsData");
        inverted = rvaFromSymbol(fromName, process, base, "RtlInsertInvertedFunctionTable");
        unloadModule(process, base);
    }
    FreeLibrary(dbghelp);

    if (tls == 0 || inverted == 0)
        return false;
    *tlsRva = tls;
    *invertedRva = inverted;
    return true;
}

bool findBySignature(DWORD* tlsRva, DWORD* invertedRva)
{
    BYTE* text = nullptr;
    SIZE_T size = 0;
    if (!getNtdllTextRange(&text, &size))
        return false;

    const BYTE* hit = findPattern(text, size, modernPattern, sizeof(modernPattern));
    if (hit != nullptr && hit - text >= 8)
        *invertedRva = (DWORD)(hit - text - 8);
    else
    {
        hit = findPattern(text, size, win81Pattern, sizeof(win81Pattern));
        if (hit != nullptr)
            *invertedRva = (DWORD)(hit - text + 0xB);
        else
        {
            hit = findPattern(text, size, legacyPattern, sizeof(legacyPattern));
            if (hit == nullptr)
                return false;
            *invertedRva = (DWORD)(hit - text);
        }
    }

    hit = findPattern(text, size, tlsPattern, sizeof(tlsPattern));
    if (hit != nullptr && hit - text >= 0x2C)
        *tlsRva = (DWORD)(hit - text - 0x2C);
    else
    {
        hit = findPattern(text, size, tlsPatternRs4, sizeof(tlsPatternRs4));
        if (hit != nullptr && hit - text >= 0x18)
            *tlsRva = (DWORD)(hit - text - 0x18);
        else
        {
            hit = findPattern(text, size, tlsPatternRs3, sizeof(tlsPatternRs3));
            if (hit == nullptr || hit - text < 0x18)
                return false;
            *tlsRva = (DWORD)(hit - text - 0x18);
        }
    }
    return true;
}

}

bool resolveNativeRoutines(InsertInvertedFunctionTableFn* insertFn, RegisterTlsDataFn* tlsFn)
{
    HMODULE ntdll = GetModuleHandleA("ntdll.dll");
    if (ntdll == nullptr)
        return false;

    GUID guid = {};
    DWORD age = 0;
    DWORD tlsRva = 0;
    DWORD invertedRva = 0;

    bool found = false;
    if (getCodeView(&guid, &age))
        found = findByTable(guid, age, &tlsRva, &invertedRva);
    if (!found)
        found = findByPdb(&tlsRva, &invertedRva);
    if (!found)
        found = findBySignature(&tlsRva, &invertedRva);
    if (!found || tlsRva == 0 || invertedRva == 0)
        return false;

    *insertFn = (InsertInvertedFunctionTableFn)((BYTE*)ntdll + invertedRva);
    *tlsFn = (RegisterTlsDataFn)((BYTE*)ntdll + tlsRva);
    return true;
}

}
