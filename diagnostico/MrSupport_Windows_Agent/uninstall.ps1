$taskName='MrSupport Diagnostic Agent'
Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item "$env:ProgramData\MrSupport\Agent" -Recurse -Force -ErrorAction SilentlyContinue
Write-Host 'Mr.Support Agent removido.'
