package com.rogueplay.remote.network

import com.sun.net.httpserver.HttpServer
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.net.InetSocketAddress

class ControlClientTest {
    private lateinit var server: HttpServer
    private var lastAuthHeader: String? = null
    private var lastMethod: String? = null
    private var lastPath: String? = null
    private var lastBody: String? = null

    @Before
    fun setUp() {
        server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
        server.createContext("/") { ex ->
            lastAuthHeader = ex.requestHeaders.getFirst("Authorization")
            lastMethod = ex.requestMethod
            lastPath = ex.requestURI.rawPath
            lastBody = ex.requestBody.bufferedReader().readText()
            val (code, reply) =
                when {
                    lastMethod == "GET" && lastPath == "/health" ->
                        200 to """{"ok":true,"service":"rogue-play-dashboard"}"""
                    lastMethod == "GET" && lastPath == "/bus/questions" ->
                        200 to
                            """{"questions":[{"id":"ev-q1","from":"gemini-3","title":"Go?","options":[{"key":"a","label":"Yes"}]}],"all_count":1,"waiting_count":1}"""
                    lastMethod == "POST" && lastPath == "/bus/answer" ->
                        201 to """{"question_id":"ev-q1"}"""
                    lastMethod == "POST" && lastPath == "/bus/task" ->
                        201 to """{"task":"Q99"}"""
                    else -> 404 to """{"error":"not found"}"""
                }
            val bytes = reply.toByteArray(Charsets.UTF_8)
            ex.responseHeaders.add("Content-Type", "application/json")
            ex.sendResponseHeaders(code, bytes.size.toLong())
            ex.responseBody.use { it.write(bytes) }
        }
        server.start()
    }

    @After
    fun tearDown() {
        server.stop(0)
    }

    @Test
    fun healthSendsBearerTokenAndParsesJson() =
        runTest {
            val client = ControlClient("127.0.0.1", server.address.port, "tok-secret-123")
            val res = client.health().getOrThrow()
            assertTrue(res.ok)
            assertEquals("rogue-play-dashboard", res.service)
            assertEquals("Bearer tok-secret-123", lastAuthHeader)
        }

    @Test
    fun questionsAndAnswerRoundTrip() =
        runTest {
            val client = ControlClient("127.0.0.1", server.address.port, "tok-secret-123")
            val qr = client.getBusQuestions().getOrThrow()
            assertEquals(1, qr.waitingCount)
            assertEquals("ev-q1", qr.questions.first().id)

            client.postBusAnswer(replyTo = "ev-q1", option = "a", body = "Ship it").getOrThrow()
            assertEquals("POST", lastMethod)
            assertEquals("/bus/answer", lastPath)
            assertTrue(lastBody!!.contains("ev-q1"))
            assertTrue(lastBody!!.contains("Ship it"))
        }

    @Test
    fun postBusTaskSendsStructuredTaskPayload() =
        runTest {
            val client = ControlClient("127.0.0.1", server.address.port, "tok-secret-123")
            val created =
                client
                    .postBusTask(
                        title = "Follow-up",
                        body = "Details",
                        task = "Q99",
                        to = listOf("gemini-3"),
                    ).getOrThrow()
            assertEquals("Q99", created.task)
            assertEquals("POST", lastMethod)
            assertEquals("/bus/task", lastPath)
            assertTrue(lastBody!!.contains("gemini-3"))
        }

    @Test
    fun http404ReturnsFailureWithServerErrorMessage() =
        runTest {
            val client = ControlClient("127.0.0.1", server.address.port, "tok-secret-123")
            val res = client.listJobs()
            assertTrue(res.isFailure)
            assertTrue(res.exceptionOrNull()!!.message!!.contains("HTTP 404"))
        }
}
