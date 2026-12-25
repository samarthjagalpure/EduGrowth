# Run in Windows PowerShell with desktop Excel installed. The input stays unchanged.
$ErrorActionPreference = 'Stop'
$base = (Resolve-Path "$PSScriptRoot/../output/EduGrowth.xlsx").Path
$dest = Join-Path (Split-Path $base) 'EduGrowth-Pivots.xlsx'
if (Test-Path $dest) { throw "Move the earlier EduGrowth-Pivots.xlsx before rebuilding." }
$app = New-Object -ComObject Excel.Application
try {
    $book = $app.Workbooks.Open($base)
    $cache = $book.PivotCaches().Create(1, 'SalesRegister')
    foreach ($field in @('Channel','Reason','Manager')) {
        $ws = $book.Worksheets.Add()
        $ws.Name = "Pivot $field"
        $pivot = $cache.CreatePivotTable($ws.Range('A4'), "By$field")
        $pivot.PivotFields($field).Orientation = 1
        if ($field -eq 'Reason') {
            $pivot.PivotFields('Reason').PivotItems('Converted').Visible = $false
            $pivot.PivotFields('Reason').PivotItems('No interaction').Visible = $false
        }
        $null = $pivot.AddDataField($pivot.PivotFields('Key'),'Lead count',-4112)
        if ($field -ne 'Reason') {
            $measure = $pivot.AddDataField($pivot.PivotFields('Won'),'Conversion rate',-4106)
            $measure.NumberFormat = '0.00%'
        }
        $pivot.TableStyle2='PivotStyleMedium9'
        $null = $ws.Columns('A:C').AutoFit()
        $sc = $book.SlicerCaches.Add($pivot,'Cycle',"Cycle$field")
        $null = $sc.Slicers.Add($ws, $null, "CycleFilter$field",'Cycle',20,680,140,180)
        if ($field -eq 'Reason') {
            $chart = $ws.ChartObjects().Add(270,25,390,260).Chart
            $chart.SetSourceData($pivot.TableRange1)
            $chart.ChartType = 57
            $chart.HasTitle=$true
            $chart.ChartTitle.Text='Reasons for leaving'
        }
    }
    $book.Worksheets.Item('Dashboard').Activate()
    $book.SaveAs($dest,51)
} finally {
    if ($book) { $book.Close($false) }
    $app.Quit()
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($app)
}
