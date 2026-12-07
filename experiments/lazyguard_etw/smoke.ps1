param([string]$ResultDir)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$exe=Join-Path $root 'build/lazyguard-etw.exe'
$session='QiLazyGuardTest-'+[guid]::NewGuid().ToString('N')
$started=$false
$p=$null
$expected=@()
$result=[ordered]@{session=$session;success=$false}
try {
    if(Test-Path "$ResultDir/cancel.flag"){throw "smoke cancelled"}
    # A fresh, real-time-only session; no persistent data collector.
    $start=& logman.exe start $session -p '{22fb2cd6-0e7b-422b-a0c7-2fad1fd0e716}' 0x10 4 -rt -bs 64 -nb 16 32 -ft 00:00:01 -ets 2>&1
    $start|Set-Content "$ResultDir/controller.log"
    if($LASTEXITCODE -ne 0){throw "logman start exit $LASTEXITCODE"}
    $started=$true
    if(Test-Path "$ResultDir/cancel.flag"){throw "smoke cancelled"}
    $query=& logman.exe query $session -ets 2>&1
    $query|Add-Content "$ResultDir/controller.log"
    $p=Start-Process -FilePath $exe -ArgumentList $session -PassThru -WindowStyle Hidden -RedirectStandardOutput "$ResultDir/listener.stdout" -RedirectStandardError "$ResultDir/listener.stderr"
    for($i=0;$i -lt 40;$i++){
        if((Get-Content "$ResultDir/listener.stdout" -ErrorAction SilentlyContinue) -contains 'READY'){break}
        if($p.HasExited){throw "listener exited $($p.ExitCode)"}
        Start-Sleep -Milliseconds 100
    }
    if((Get-Content "$ResultDir/listener.stdout") -notcontains 'READY'){throw 'listener not ready'}
    for($i=0;$i -lt 5;$i++){
        $child=Start-Process "$env:windir/system32/cmd.exe" -ArgumentList '/d','/c','exit','0' -PassThru -WindowStyle Hidden
        $expected+= $child.Id
        if(!$child.WaitForExit(3000)){throw 'test child timeout'}
        if($child.ExitCode -ne 0){throw 'test child failed'}
    }
    $result.expectedPids=$expected
    $result.expectedParent=$PID
    Start-Sleep -Seconds 2
    & logman.exe stop $session -ets 2>&1 | Add-Content "$ResultDir/controller.log"
    if($LASTEXITCODE -ne 0){throw 'stop session failed'}
    $started=$false
    if(!$p.WaitForExit(5000)){throw 'listener drain timeout'}
    $result.exitCode=$p.ExitCode
    try{$result.cpuSeconds=$p.TotalProcessorTime.TotalSeconds}catch{}
    $lines=Get-Content "$ResultDir/listener.stdout"
    $rows=@($lines|Where-Object {$_ -match '^EVENT (\d+) (\d+) (\d+) (\d+)$'}|ForEach-Object {$a=$_.Split(' ');[pscustomobject]@{id=[int]$a[1];pid=[uint32]$a[2];parent=[uint32]$a[3];version=[int]$a[4]}})
    $result.matches=@($rows|Where-Object pid -in $expected)
    $result.summary=@($lines|Where-Object {$_ -match '^(SUMMARY|STATUS) '})
    foreach($id in $expected){
        if(!($rows|Where-Object {$_.pid -eq $id -and $_.id -eq 1 -and $_.parent -eq $PID})){throw "missing start/parent for $id"}
        if(!($rows|Where-Object {$_.pid -eq $id -and $_.id -eq 2})){throw "missing stop for $id"}
    }
    if($p.ExitCode -ne 0){throw 'listener failed'}
    $result.success=$true
}catch{$result.error=$_.Exception.Message}
finally{
    if($started){& logman.exe stop $session -ets 2>&1|Add-Content "$ResultDir/controller.log"}
    if($p -and !$p.HasExited){$p.Kill();$p.WaitForExit()}
    $result|ConvertTo-Json -Depth 6|Set-Content "$ResultDir/result.json" -Encoding utf8
}
