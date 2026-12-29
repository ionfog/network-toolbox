# Only aggregate counts and radio measurements leave this process.
$ErrorActionPreference = 'Stop'
$result = @{ wifi = 'unknown' }
try {
    $adapters = @(Get-NetAdapter | Where-Object Status -eq Up)
    $indices = @($adapters.ifIndex)
    $result.up = $adapters.Count
    $result.ipv4 = @(Get-NetIPAddress -AddressFamily IPv4 | Where-Object {
        $_.InterfaceIndex -in $indices -and $_.AddressState -eq 'Preferred'
    }).Count
    $routes = @(Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue |
        Where-Object { $_.InterfaceIndex -in $indices })
    $result.routes = $routes.Count
    $result.gateways = @($routes | Where-Object NextHop -ne '0.0.0.0' |
        Select-Object -ExpandProperty NextHop -Unique).Count
    $result.dns_configured = @(Get-DnsClientServerAddress -AddressFamily IPv4 |
        Where-Object { $_.InterfaceIndex -in $indices -and $_.ServerAddresses }).Count -gt 0
} catch { }
try {
    $radio = & "$env:SystemRoot\System32\netsh.exe" wlan show interfaces 2>$null
    $patterns = @{
        signal_pct = 'Signal|信号'
        channel = 'Channel|信道|频道'
        rx_mbps = 'Receive rate[^:]*|接收速率[^:]*'
        tx_mbps = 'Transmit rate[^:]*|传输速率[^:]*|发送速率[^:]*'
    }
    foreach ($field in $patterns.Keys) {
        foreach ($line in $radio) {
            if ($line -match ('^\s*(?:' + $patterns[$field] + ')\s*:\s*([0-9.,]+)')) {
                $result[$field] = [double]::Parse($Matches[1].Replace(',', '.'), [cultureinfo]::InvariantCulture)
                break
            }
        }
    }
    if ($result.ContainsKey('signal_pct')) { $result.wifi = 'connected' }
} catch { }
$result | ConvertTo-Json -Compress
