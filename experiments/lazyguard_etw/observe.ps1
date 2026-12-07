param([Parameter(Mandatory)][string]$ResultDir,[ValidateRange(10,86400)][int]$DurationSeconds=30)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$exe=Join-Path $root 'build/lazyguard-etw.exe'
$session='QiLazyGuardObserve-'+[guid]::NewGuid().ToString('N')
$p=$null
$started=$false
$result=[ordered]@{session=$session;success=$false;durationRequested=$DurationSeconds;logicalProcessors=[Environment]::ProcessorCount}
$samples=[System.Collections.Generic.List[object]]::new()
$expected=[System.Collections.Generic.List[uint32]]::new()
try {
    if(Test-Path "$ResultDir/cancel.flag"){throw 'cancelled before start'}
    # Harness only: consumer remains pure Qi. Trace property offsets
    # checked by the x64 Windows header oracle (layout.c).
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class LazyGuardProbe {
    [StructLayout(LayoutKind.Sequential)]
    public struct IO { public ulong ReadOps, WriteOps, OtherOps, ReadBytes, WriteBytes, OtherBytes; }
    [DllImport("kernel32.dll", SetLastError=true)]
    public static extern bool GetProcessIoCounters(IntPtr process, out IO io);
    [DllImport("advapi32.dll", CharSet=CharSet.Unicode, ExactSpelling=true)]
    static extern uint ControlTraceW(ulong handle, string name, IntPtr props, uint control);
    public static uint[] Trace(string name, uint control) {
        const int size=120+4096;
        IntPtr p=Marshal.AllocHGlobal(size);
        try {
            Marshal.Copy(new byte[size],0,p,size);
            Marshal.WriteInt32(p,0,size);
            Marshal.WriteInt32(p,116,120);
            Marshal.WriteInt32(p,112,120+2048);
            uint code=ControlTraceW(0,name,p,control);
            return new uint[]{code,unchecked((uint)Marshal.ReadInt32(p,88)),unchecked((uint)Marshal.ReadInt32(p,100))};
        } finally { Marshal.FreeHGlobal(p); }
    }
}
'@
    if(Test-Path "$ResultDir/cancel.flag"){throw 'cancelled before session'}
    & logman.exe start $session -p '{22fb2cd6-0e7b-422b-a0c7-2fad1fd0e716}' 0x10 4 -rt -bs 64 -nb 16 32 -ft 00:00:01 -ets 2>&1 | Set-Content "$ResultDir/controller.log"
    if($LASTEXITCODE -ne 0){throw "logman start failed: $LASTEXITCODE"}
    $started=$true
    if(Test-Path "$ResultDir/cancel.flag"){throw 'cancelled'}
    $p=Start-Process -FilePath $exe -ArgumentList $session -PassThru -WindowStyle Hidden -RedirectStandardOutput "$ResultDir/listener.stdout" -RedirectStandardError "$ResultDir/listener.stderr"
    $result.pid=$p.Id
    for($i=0;$i -lt 50;$i++){
        if((Get-Content "$ResultDir/listener.stdout" -ErrorAction SilentlyContinue) -contains 'READY'){break}
        if($p.HasExited){throw "listener exited before ready: $($p.ExitCode)"}
        Start-Sleep -Milliseconds 100
    }
    if((Get-Content "$ResultDir/listener.stdout") -notcontains 'READY'){throw 'listener not ready'}
    $nativeHandle=$p.Handle
    $timer=[Diagnostics.Stopwatch]::StartNew()
    function Sample {
        $p.Refresh()
        if($p.HasExited){throw 'listener exited during observation'}
        $io=[LazyGuardProbe+IO]::new()
        if(![LazyGuardProbe]::GetProcessIoCounters($nativeHandle,[ref]$io)){throw 'GetProcessIoCounters failed'}
        $samples.Add([pscustomobject]@{
            elapsed=$timer.Elapsed.TotalSeconds; cpuSeconds=$p.TotalProcessorTime.TotalSeconds
            workingSetBytes=$p.WorkingSet64; privateBytes=$p.PrivateMemorySize64; peakWorkingSetBytes=$p.PeakWorkingSet64
            readOps=$io.ReadOps; writeOps=$io.WriteOps; readBytes=$io.ReadBytes; writeBytes=$io.WriteBytes
            otherOps=$io.OtherOps; otherBytes=$io.OtherBytes
        })
    }
    function TestChildren {
        for($i=0;$i -lt 5;$i++){
            $child=Start-Process "$env:windir/system32/cmd.exe" -ArgumentList '/d','/c','exit','0' -PassThru -WindowStyle Hidden
            $expected.Add([uint32]$child.Id)
            if(!$child.WaitForExit(3000)){throw 'test child timeout'}
            if($child.ExitCode -ne 0){throw 'test child failed'}
        }
    }
    Sample
    TestChildren
    $result.initialExpected=@($expected.ToArray())
    $nextSample=5
    while($timer.Elapsed.TotalSeconds -lt ($DurationSeconds-3)){
        if(Test-Path "$ResultDir/cancel.flag"){throw 'cancelled during observation'}
        if($timer.Elapsed.TotalSeconds -ge $nextSample){Sample;$nextSample+=5}
        Start-Sleep -Milliseconds 250
    }
    $expected.Clear()
    TestChildren
    $result.finalExpected=@($expected.ToArray())
    while($timer.Elapsed.TotalSeconds -lt $DurationSeconds){
        if(Test-Path "$ResultDir/cancel.flag"){throw 'cancelled during observation'}
        Start-Sleep -Milliseconds 100
    }
    Sample
    $result.elapsedSeconds=$timer.Elapsed.TotalSeconds
    $loss=[LazyGuardProbe]::Trace($session,1)
    $result.etwStopCode=$loss[0]
    if($loss[0] -ne 0){throw "ControlTraceW stop failed: $($loss[0])"}
    $started=$false
    $result.etwEventsLost=$loss[1];$result.etwRealtimeBuffersLost=$loss[2]
    if(!$p.WaitForExit(10000)){throw 'listener drain timeout'}
    $result.exitCode=$p.ExitCode
    $lines=Get-Content "$ResultDir/listener.stdout"
    $rows=@($lines|Where-Object {$_ -match '^EVENT (\d+) (\d+) (\d+) (\d+)$'}|ForEach-Object {
        $a=$_.Split(' ');[pscustomobject]@{id=[int]$a[1];pid=[uint32]$a[2];parent=[uint32]$a[3];version=[int]$a[4]}
    })
    $summary=@($lines|Where-Object {$_ -match '^SUMMARY (\d+) (\d+) (\d+) (\d+) (\d+)$'})
    if($summary.Count -ne 1){throw 'missing or duplicate summary'}
    $s=$summary[0].Split(' ')
    $result.total=[long]$s[1];$result.starts=[long]$s[2];$result.stops=[long]$s[3];$result.unsupported=[long]$s[4];$result.overwritten=[long]$s[5];$result.retained=$rows.Count
    if($result.total -ne $result.starts+$result.stops+$result.unsupported -or $result.starts+$result.stops -ne $result.retained+$result.overwritten -or $result.retained -gt 512){throw 'counter invariant failed'}
    $result.status=@($lines|Where-Object {$_ -match '^STATUS '})
    $result.expectedParent=$PID
    $result.matches=@($rows|Where-Object pid -in $result.finalExpected)
    $verify=$result.finalExpected
    if($result.overwritten -eq 0){$verify=@($result.initialExpected)+@($verify)}
    foreach($id in $verify){
        if(!($rows|Where-Object {$_.pid -eq $id -and $_.id -eq 1 -and $_.parent -eq $PID})){throw "missing start/parent $id"}
        if(!($rows|Where-Object {$_.pid -eq $id -and $_.id -eq 2})){throw "missing stop $id"}
    }
    if($p.ExitCode -ne 0 -or $result.etwEventsLost -ne 0 -or $result.etwRealtimeBuffersLost -ne 0 -or $result.unsupported -ne 0){throw 'listener error, rejected layout or ETW loss'}
    $first=$samples[0];$last=$samples[$samples.Count-1];$elapsed=$last.elapsed-$first.elapsed
    $result.sampleSeconds=$elapsed
    $result.cpuSeconds=$last.cpuSeconds-$first.cpuSeconds
    $result.cpuPercentOneCore=100*$result.cpuSeconds/$elapsed
    $result.cpuPercentMachine=$result.cpuPercentOneCore/$result.logicalProcessors
    $result.maxSampledWorkingSetBytes=($samples|Measure-Object workingSetBytes -Maximum).Maximum
    $result.maxSampledPrivateBytes=($samples|Measure-Object privateBytes -Maximum).Maximum
    $result.peakWorkingSetBytes=$last.peakWorkingSetBytes
    $result.ioReadBytes=$last.readBytes-$first.readBytes;$result.ioWriteBytes=$last.writeBytes-$first.writeBytes
    $result.ioReadOps=$last.readOps-$first.readOps;$result.ioWriteOps=$last.writeOps-$first.writeOps
    $result.success=$true
}catch{$result.error=$_.Exception.Message}
finally{
    if($started){
        & logman.exe stop $session -ets 2>&1|Add-Content "$ResultDir/controller.log"
        $result.cleanupExitCode=$LASTEXITCODE
    }
    if($p -and !$p.HasExited){$p.Kill();$p.WaitForExit()}
    $result.samples=@($samples.ToArray())
    $result|ConvertTo-Json -Depth 6|Set-Content "$ResultDir/result.json" -Encoding utf8
}
if(!$result.success){exit 1}
