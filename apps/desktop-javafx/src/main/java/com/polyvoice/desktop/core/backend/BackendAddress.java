package com.polyvoice.desktop.core.backend;

import java.net.URI;

public final class BackendAddress {
    private BackendAddress() { }

    public static URI parse(String address) {
        URI base = URI.create(address.strip());
        String scheme = base.getScheme();
        if ((!"http".equalsIgnoreCase(scheme) && !"https".equalsIgnoreCase(scheme))
                || base.getHost() == null || base.getUserInfo() != null
                || base.getQuery() != null || base.getFragment() != null) {
            throw new IllegalArgumentException("Nhập địa chỉ backend HTTP hoặc HTTPS hợp lệ.");
        }
        return URI.create(base.toASCIIString().replaceFirst("/+$", ""));
    }

    public static URI route(URI base, String path) {
        return URI.create(base.toASCIIString() + path);
    }
}
