#Requires -Version 5.1
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [ValidateNotNullOrEmpty()]
    [string[]]$Name
)

$ErrorActionPreference = 'Stop'
$source = $PSScriptRoot
$target = Join-Path $HOME '.agents/skills'
$skills = @(Get-ChildItem -LiteralPath $source -Directory | Where-Object {
    Test-Path -LiteralPath (Join-Path $_.FullName 'SKILL.md') -PathType Leaf
})

if ($Name) {
    foreach ($requested in $Name) {
        if ($requested -notin $skills.Name) {
            throw "Unknown skill: $requested"
        }
    }
    $skills = @($skills | Where-Object { $_.Name -in $Name })
}

if ($skills.Count -eq 0) {
    throw 'No skills found.'
}

Write-Host "Source: $source"
Write-Host "Target: $target"

$installed = 0
$skipped = 0
$failed = 0
$planned = 0

foreach ($skill in $skills) {
    $destination = Join-Path $target $skill.Name
    try {
        $existing = $null
        if (Test-Path -LiteralPath $target -PathType Container) {
            $existing = Get-ChildItem -LiteralPath $target -Force | Where-Object {
                $_.Name -eq $skill.Name
            }
        }

        if ($null -ne $existing) {
            $linkTarget = @($existing.Target)[0]
            if ($existing.LinkType -eq 'SymbolicLink' -and $linkTarget) {
                if (-not [IO.Path]::IsPathRooted($linkTarget)) {
                    $linkTarget = Join-Path $target $linkTarget
                }
                if ([IO.Path]::GetFullPath($linkTarget).TrimEnd('\', '/') -eq $skill.FullName.TrimEnd('\', '/')) {
                    Write-Host "[SKIPPED] $($skill.Name) (already installed)"
                    $skipped++
                    continue
                }
            }
            throw "Destination already exists: $destination. Resolve the conflict manually."
        }

        if ($PSCmdlet.ShouldProcess($destination, "Create symbolic link to $($skill.FullName)")) {
            if (-not (Test-Path -LiteralPath $target -PathType Container)) {
                New-Item -ItemType Directory -Path $target -Force -ErrorAction Stop | Out-Null
            }
            New-Item -ItemType SymbolicLink -Path $destination -Target $skill.FullName -ErrorAction Stop | Out-Null
            Write-Host "[INSTALLED] $($skill.Name)"
            $installed++
        } else {
            Write-Host "[PLANNED/DECLINED] $($skill.Name)"
            $planned++
        }
    } catch {
        Write-Warning "[FAILED] $($skill.Name): $($_.Exception.Message)"
        $failed++
    }
}

Write-Host ""
Write-Host "Installed: $installed"
Write-Host "Skipped:   $skipped"
Write-Host "Failed:    $failed"
Write-Host "Planned/declined: $planned"

if ($failed -gt 0) {
    Write-Warning 'On Windows, symbolic link creation may require Developer Mode or an elevated PowerShell. No existing skills were intentionally replaced.'
    exit 1
}
