@echo off
rem PlaceMap - pick and place helper for circuit boards. Copy this file into any Altium, KiCad, Eagle or Fusion project folder and double-click it.
rem It reads the board and BOM files in its own folder, puts them in a page, and opens the page.
rem It does not change your project and sends none of your files to the internet.
title PlaceMap - pick and place helper
echo Looking for the board and BOM in this folder...
set "PLACEMAP_SELF=%~f0"
powershell -NoProfile -Command ^
 "$ErrorActionPreference='Stop'; $me=$env:PLACEMAP_SELF; $dir=[IO.Path]::GetDirectoryName($me).TrimEnd('\');" ^
 "$html=[IO.File]::ReadAllText($me); $html=$html.Substring($html.IndexOf('<!DOCTYPE '+'html>'));" ^
 "$skip='\\(History|__Previews|\.git|node_modules|[^\\]*-backups)\\|\\~\$|_autosave-|-save\.kicad_pcb$';" ^
 "$all=@(Get-ChildItem -LiteralPath ($dir+'\') -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.FullName.Substring($dir.Length) -notmatch $skip } | Sort-Object LastWriteTime -Descending);" ^
 "$pcb=@($all | Where-Object { $_.Extension -match '^\.(PcbDoc|kicad_pcb|f?brd)$' } | Select-Object -First 8);" ^
 "$prj=@($all | Where-Object { $_.Extension -match '^\.PrjPcb$' -and $_.Length -lt 20000000 } | Select-Object -First 20);" ^
 "$bom=@($all | Where-Object { $_.Extension -match '^\.(xlsx|csv)$' -and $_.Length -lt 5000000 } | Select-Object -First 40);" ^
 "if ($pcb.Count -eq 0) { Write-Host ''; Write-Host 'No .PcbDoc, .kicad_pcb, .brd or .fbrd file was found here:'; Write-Host $dir; Write-Host 'Copy this file into your PCB project folder and run it there.'; exit 1 };" ^
 "$rows=foreach ($f in ($pcb+$prj+$bom)) { try { $s=[IO.File]::Open($f.FullName,'Open','Read','ReadWrite'); $m=New-Object IO.MemoryStream; $s.CopyTo($m); $s.Close();" ^
 "$name=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($f.FullName.Substring($dir.Length+1)));" ^
 "$time=[long]($f.LastWriteTimeUtc-[datetime]'1970-01-01').TotalMilliseconds;" ^
 "$name+'|'+$time+'|'+[Convert]::ToBase64String($m.ToArray()) } catch { Write-Host ('Could not read '+$f.Name) } };" ^
 "$out=[IO.Path]::Combine($env:LOCALAPPDATA,'PlaceMap'); [void][IO.Directory]::CreateDirectory($out);" ^
 "$id=$dir -replace '[^A-Za-z0-9]+','_'; if ($id.Length -gt 100) { $id=$id.Substring($id.Length-100) };" ^
 "$page=[IO.Path]::Combine($out,$id+'.html');" ^
 "[IO.File]::WriteAllText($page,$html.Replace('@@PROJECT@@',($rows -join [char]10)));" ^
 "Start-Process -FilePath $page"
if errorlevel 1 pause
exit /b

