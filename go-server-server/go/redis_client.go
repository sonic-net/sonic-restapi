package restapi

import (
	"context"
	"net"
	"time"

	"github.com/redis/go-redis/v9"
	"swsscommon/redisconn"
)

func newRedisClient(options *redis.Options) *redis.Client {
	if options.Network == "unix" && options.TLSConfig == nil {
		// Match go-redis before NewClient clones and normalizes the options.
		timeout := options.DialTimeout
		switch {
		case timeout == 0:
			timeout = 5 * time.Second
		case timeout < 0:
			timeout = 0
		}
		options.Dialer = func(ctx context.Context, _ string, address string) (net.Conn, error) {
			return redisconn.DialUnixContext(ctx, address, timeout, true)
		}
	}
	return redis.NewClient(options)
}
