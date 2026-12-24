# 用法：topdf.ps1 -list 清單.txt（UTF-8，每行「docx<TAB>pdf」）。開獨立的隱藏 Word，不碰使用者開著的檔案
param([string]$list)
$a = New-Object -ComObject Word.Application
try { foreach ($l in [IO.File]::ReadAllLines($list)) {
  [string]$i, [string]$o = $l.Split("`t")
  $d = $a.Documents.Open($i, $false, $true); $d.ExportAsFixedFormat($o, 17); $d.Close($false)
} } finally { $a.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($a) }
