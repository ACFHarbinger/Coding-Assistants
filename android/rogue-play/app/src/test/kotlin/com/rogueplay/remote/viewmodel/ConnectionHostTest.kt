package com.rogueplay.remote.viewmodel

import com.rogueplay.remote.ui.isValidServerHost
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ConnectionHostTest {
    @Test
    fun testParseHostPortDefault() {
        val (host, port) = parseHostPort("192.168.1.100")
        assertEquals("192.168.1.100", host)
        assertEquals(DEFAULT_CONTROL_PORT, port)
    }

    @Test
    fun testParseHostPortCustomPortAndScheme() {
        val (host, port) = parseHostPort("http://192.168.1.100:18877/")
        assertEquals("192.168.1.100", host)
        assertEquals(18877, port)
    }

    @Test
    fun testParseHostPortHostname() {
        val (host, port) = parseHostPort("desktop-pc:8877")
        assertEquals("desktop-pc", host)
        assertEquals(8877, port)
    }

    @Test
    fun testParseHostPortInvalidPortFallback() {
        val (host, port) = parseHostPort("10.0.0.5:99999")
        assertEquals("10.0.0.5:99999", host)
        assertEquals(DEFAULT_CONTROL_PORT, port)
    }

    @Test
    fun testIsValidServerHost() {
        assertTrue(isValidServerHost("192.168.1.1"))
        assertTrue(isValidServerHost("192.168.1.1:8877"))
        assertTrue(isValidServerHost("localhost"))
        assertTrue(isValidServerHost("my-desktop:8877"))
        assertFalse(isValidServerHost(""))
        assertFalse(isValidServerHost("192.168.1.300"))
        assertFalse(isValidServerHost("192.168.1.1:invalid"))
        assertFalse(isValidServerHost("192.168.1.1:70000"))
    }
}
