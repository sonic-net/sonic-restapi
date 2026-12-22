package restapi

import (
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"net"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestIPAndPrefixHelpers(t *testing.T) {
	if !IsValidIP("10.0.0.1") {
		t.Fatal("expected valid IPv4")
	}
	if IsValidIP("2001:db8::1") || IsValidIP("not-an-ip") {
		t.Fatal("expected non-IPv4 to fail IsValidIP")
	}
	if !IsValidIPBoth("2001:db8::1") {
		t.Fatal("expected valid IPv6 for IsValidIPBoth")
	}
	if got := ExtractIPsFromString("10.0.0.1,bad,192.168.1.2"); len(got) != 2 || got[0] != "10.0.0.1" || got[1] != "192.168.1.2" {
		t.Fatalf("unexpected extracted IPs: %v", got)
	}
	ip, mask, err := ParseIPPrefix("10.1.2.3/24")
	if err != nil || ip != "10.1.2.3" || mask != 24 {
		t.Fatalf("unexpected ParseIPPrefix result: ip=%q mask=%d err=%v", ip, mask, err)
	}
	if _, _, err := ParseIPPrefix("2001:db8::1/64"); err == nil {
		t.Fatal("expected IPv6 to fail ParseIPPrefix")
	}
	if ip, mask, err := ParseIPBothPrefix("2001:db8::1/64"); err != nil || ip != "2001:db8::1" || mask != 64 {
		t.Fatalf("unexpected ParseIPBothPrefix result: ip=%q mask=%d err=%v", ip, mask, err)
	}
	if got := IpToInt32(net.ParseIP("10.0.0.1")); got != 0x0a000001 {
		t.Fatalf("unexpected IpToInt32: 0x%x", got)
	}
}

func TestVlanAndRouteHelpers(t *testing.T) {
	if id, err := validateVlanID("100"); err != nil || id != 100 {
		t.Fatalf("expected valid VLAN 100, got %d %v", id, err)
	}
	if _, err := validateVlanID("1"); err == nil {
		t.Fatal("expected VLAN 1 to be rejected")
	}
	if _, err := validateVlanID("4095"); err == nil {
		t.Fatal("expected VLAN 4095 to be rejected")
	}
	ok, err := isBMNextHop("10.0.0.5/32", []string{"10.0.0.0/24"})
	if err != nil || !ok {
		t.Fatalf("expected baremetal nexthop match, got ok=%v err=%v", ok, err)
	}
}

func TestCommonNameMatch(t *testing.T) {
	orig := trustedCertCommonNames
	defer func() { trustedCertCommonNames = orig }()
	trustedCertCommonNames = []string{"exact.sonic.local", "*.example.org"}

	makeReq := func(cn string) *http.Request {
		return &http.Request{
			TLS: &tls.ConnectionState{
				PeerCertificates: []*x509.Certificate{
					{Subject: pkix.Name{CommonName: cn}},
				},
			},
		}
	}

	if !CommonNameMatch(makeReq("exact.sonic.local")) {
		t.Fatal("expected exact CN match")
	}
	if !CommonNameMatch(makeReq("client.example.org")) {
		t.Fatal("expected wildcard CN match")
	}
	if CommonNameMatch(makeReq("untrusted.other.net")) {
		t.Fatal("expected untrusted CN rejection")
	}
}

func TestRouterIndexEndpoint(t *testing.T) {
	router := NewRouter()
	req := httptest.NewRequest(http.MethodGet, "/v1/", nil)
	rec := httptest.NewRecorder()
	router.ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200 OK, got %d", rec.Code)
	}
	if rec.Body.String() != "Sonic MSEE Restful API v1!" {
		t.Fatalf("unexpected body: %q", rec.Body.String())
	}
}
