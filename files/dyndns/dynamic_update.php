<?php // phpcs:disable PSR1.Files.SideEffects

/**
 * Dynamic DNS update endpoint of the mailserver role (dyndns2 style).
 *
 * Apache has already checked the login: mod_authnz_pam with the PAM service
 * httpd-dyndns asks SSSD and so LDAP (templates/httpd/dyndns-le-ssl.conf.j2).
 * The user name is in REMOTE_USER, and this script trusts only that variable.
 * A user may change the names in the zone <user>.dyndns.<domain> and nothing
 * else. The generic account dyndns, kept for the generic client scripts (an
 * LDAP account that SSSD refuses in every other PAM service), may change the
 * names with one label in the zone dyndns.<domain>. The records are changed
 * through the API of PowerDNS.
 *
 * Request: ?hostname=<name>&myip=<address>[&verbose=1], a missing myip or the
 * value auto means the address of the client. Answers (one line per address):
 *   good <ip>   the record was replaced
 *   nochg <ip>  the record had the address already
 *   nohost      the zone of the user does not exist
 *   notfqdn     the host name is not valid or not in the zone of the user
 *   badip       the address is not an IPv4 or IPv6 address
 *   badauth     no user (HTTP 401)
 *   911         the update failed on the server (HTTP 500)
 */

declare(strict_types=1);

const DYNDNS_TTL = 60;
const DYNDNS_SETTINGS_FILE = '/etc/dyndns/settings.json';
const DYNDNS_GENERIC_USER = 'dyndns';

/**
 * Send the answer and stop.
 *
 * @return never
 */
function respond(int $status, string $text)
{
    http_response_code($status);
    header('Content-Type: text/plain; charset=utf-8');
    header('Cache-Control: no-store');
    echo $text . "\n";
    exit;
}

/** A query parameter as trimmed text; an array or other non-text value gets the answer $error. */
function query_value(string $name, string $error): string
{
    $value = $_GET[$name] ?? '';
    if (!is_string($value)) {
        respond(200, $error);
    }
    return trim($value);
}

/** A call of the PowerDNS API: [HTTP status, body]. */
function api_call(array $settings, string $method, string $path, ?array $body): array
{
    $header = 'X-API-Key: ' . $settings['key'] . "\r\nAccept: application/json\r\n";
    $http = ['method' => $method, 'ignore_errors' => true, 'timeout' => 10];
    if ($body !== null) {
        $header .= "Content-Type: application/json\r\n";
        $http['content'] = json_encode($body);
    }
    $http['header'] = $header;
    $raw = @file_get_contents(
        $settings['api'] . $path,
        false,
        stream_context_create(['http' => $http])
    );
    $status = 0;
    if (
        isset($http_response_header[0])
        && preg_match('#^HTTP/\S+\s+(\d+)#', $http_response_header[0], $match)
    ) {
        $status = (int) $match[1];
    }
    return [$status, $raw === false ? '' : $raw];
}

/** The record type and the canonical text of an address, or null. */
function classify_address(string $address): ?array
{
    if (filter_var($address, FILTER_VALIDATE_IP, FILTER_FLAG_IPV4) !== false) {
        return ['A', $address];
    }
    if (filter_var($address, FILTER_VALIDATE_IP, FILTER_FLAG_IPV6) !== false) {
        $packed = inet_pton($address);
        $text = $packed === false ? false : inet_ntop($packed);
        return ['AAAA', $text === false ? $address : $text];
    }
    return null;
}

$settings = json_decode((string) @file_get_contents(DYNDNS_SETTINGS_FILE), true);
if (!is_array($settings) || !isset($settings['domain'], $settings['api'], $settings['key'])) {
    respond(500, '911');
}

$user = strtolower($_SERVER['REMOTE_USER'] ?? '');
// The user is the label of its zone (<user>.dyndns.<domain>), so it follows
// the rule of the usernames of the role (tasks/misc/normalize_users.yml)
if (!preg_match('/^[a-z]([a-z0-9-]{0,29}[a-z0-9])?$/', $user)) {
    respond(401, 'badauth');
}
$generic = $user === DYNDNS_GENERIC_USER;
$zone = ($generic ? '' : $user . '.') . 'dyndns.' . strtolower((string) $settings['domain']);

$hostname = strtolower(rtrim(query_value('hostname', 'notfqdn'), '.'));
$label = '[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?';
if (strlen($hostname) > 253 || !preg_match('/^(?:' . $label . '\.)+' . $label . '$/', $hostname)) {
    respond(200, 'notfqdn');
}
if ($hostname !== $zone && substr($hostname, -(strlen($zone) + 1)) !== '.' . $zone) {
    respond(200, 'notfqdn');
}
// The zones of the users are below the generic zone: the generic account
// changes single labels only, never a name in the zone of a user
if (
    $generic && $hostname !== $zone
    && strpos(substr($hostname, 0, -(strlen($zone) + 1)), '.') !== false
) {
    respond(200, 'notfqdn');
}

$myip = query_value('myip', 'badip');
// The client script of PowerAdmin sends the IPv6 address as myip6 and no myip
$myip6 = query_value('myip6', 'badip');
if ($myip6 !== '') {
    $myip = $myip === '' ? $myip6 : $myip . ',' . $myip6;
}
if ($myip === '' || strtolower($myip) === 'auto') {
    $myip = $_SERVER['REMOTE_ADDR'] ?? '';
}
$wanted = [];
foreach (explode(',', $myip) as $candidate) {
    $classified = classify_address(trim($candidate));
    if ($classified === null) {
        respond(200, 'badip');
    }
    $wanted[$classified[0]][] = $classified[1];
}

$zone_path = '/api/v1/servers/localhost/zones/' . rawurlencode($zone . '.');
$lines = [];
foreach ($wanted as $type => $addresses) {
    $addresses = array_values(array_unique($addresses));
    sort($addresses);

    [$status, $raw] = api_call(
        $settings,
        'GET',
        $zone_path . '?rrset_name=' . rawurlencode($hostname . '.') . '&rrset_type=' . $type,
        null
    );
    if ($status === 404) {
        respond(200, 'nohost');
    }
    if ($status !== 200) {
        respond(500, '911');
    }
    $current = [];
    $data = json_decode($raw, true);
    foreach ((is_array($data) ? ($data['rrsets'] ?? []) : []) as $rrset) {
        if (strtolower((string) $rrset['name']) !== $hostname . '.' || $rrset['type'] !== $type) {
            continue;
        }
        foreach ($rrset['records'] as $record) {
            if (($record['disabled'] ?? false) !== true) {
                $classified = classify_address((string) $record['content']);
                $current[] = $classified === null ? (string) $record['content'] : $classified[1];
            }
        }
    }
    $current = array_values(array_unique($current));
    sort($current);

    if ($current === $addresses) {
        $lines[] = 'nochg ' . implode(',', $addresses);
        continue;
    }

    $records = [];
    foreach ($addresses as $address) {
        $records[] = ['content' => $address, 'disabled' => false];
    }
    [$status] = api_call($settings, 'PATCH', $zone_path, ['rrsets' => [[
        'name' => $hostname . '.',
        'type' => $type,
        'ttl' => DYNDNS_TTL,
        'changetype' => 'REPLACE',
        'records' => $records,
    ]]]);
    if ($status !== 204 && $status !== 200) {
        respond(500, '911');
    }
    $lines[] = 'good ' . implode(',', $addresses);
}

respond(200, implode("\n", $lines));
