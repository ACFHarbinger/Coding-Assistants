package com.rogueplay.remote.network

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

interface ControlApi {
    suspend fun health(): Result<HealthResponse>

    suspend fun listJobs(): Result<JobsResponse>

    suspend fun getJob(jobId: String): Result<JobRecord>

    suspend fun listWorkbenchRuns(): Result<WorkbenchRunsResponse>

    suspend fun listTasks(): Result<TasksResponse>

    suspend fun updateTask(
        taskId: String,
        status: String,
        note: String = "",
    ): Result<TaskRecord>

    suspend fun getBusBoard(): Result<BoardResponse>

    suspend fun getBusClaims(): Result<ClaimsResponse>

    suspend fun getBusQuestions(includeAnswered: Boolean = false): Result<QuestionsResponse>

    suspend fun postBusAnswer(
        replyTo: String,
        option: String? = null,
        body: String? = null,
    ): Result<Unit>

    suspend fun postBusTask(
        title: String,
        body: String = "",
        task: String? = null,
        to: List<String> = emptyList(),
    ): Result<BusTaskCreatedResponse>
}

class ControlClient(
    host: String,
    port: Int,
    private val bearerToken: String,
    scheme: String = "http",
    private val connectTimeoutMs: Int = 8_000,
    private val readTimeoutMs: Int = 12_000,
) : ControlApi {
    val baseUrl: String = "$scheme://$host:$port"

    private val json =
        Json {
            ignoreUnknownKeys = true
            coerceInputValues = true
            encodeDefaults = false
        }

    override suspend fun health(): Result<HealthResponse> =
        request("GET", "/health").mapCatching { json.decodeFromString<HealthResponse>(it) }

    override suspend fun listJobs(): Result<JobsResponse> =
        request("GET", "/jobs").mapCatching { json.decodeFromString<JobsResponse>(it) }

    override suspend fun getJob(jobId: String): Result<JobRecord> =
        request("GET", "/jobs/$jobId").mapCatching { json.decodeFromString<JobRecord>(it) }

    override suspend fun listWorkbenchRuns(): Result<WorkbenchRunsResponse> =
        request("GET", "/workbench/runs").mapCatching {
            json.decodeFromString<WorkbenchRunsResponse>(it)
        }

    override suspend fun listTasks(): Result<TasksResponse> =
        request("GET", "/tasks").mapCatching { json.decodeFromString<TasksResponse>(it) }

    override suspend fun updateTask(
        taskId: String,
        status: String,
        note: String,
    ): Result<TaskRecord> {
        val payload = json.encodeToString(TaskPatchRequest(status = status, note = note))
        return request("PATCH", "/tasks/$taskId", payload).mapCatching {
            json.decodeFromString<TaskRecord>(it)
        }
    }

    override suspend fun getBusBoard(): Result<BoardResponse> =
        request("GET", "/bus/board").mapCatching { json.decodeFromString<BoardResponse>(it) }

    override suspend fun getBusClaims(): Result<ClaimsResponse> =
        request("GET", "/bus/claims").mapCatching { json.decodeFromString<ClaimsResponse>(it) }

    override suspend fun getBusQuestions(includeAnswered: Boolean): Result<QuestionsResponse> {
        val path = if (includeAnswered) "/bus/questions?all=1" else "/bus/questions"
        return request("GET", path).mapCatching { json.decodeFromString<QuestionsResponse>(it) }
    }

    override suspend fun postBusAnswer(
        replyTo: String,
        option: String?,
        body: String?,
    ): Result<Unit> {
        val payload =
            json.encodeToString(
                AnswerRequest(
                    replyTo = replyTo,
                    option = option?.takeIf { it.isNotBlank() },
                    body = body?.takeIf { it.isNotBlank() },
                ),
            )
        return request("POST", "/bus/answer", payload).map { Unit }
    }

    override suspend fun postBusTask(
        title: String,
        body: String,
        task: String?,
        to: List<String>,
    ): Result<BusTaskCreatedResponse> {
        val payload =
            json.encodeToString(
                BusTaskRequest(
                    title = title,
                    body = body,
                    task = task?.takeIf { it.isNotBlank() },
                    to = to.filter { it.isNotBlank() },
                ),
            )
        return request("POST", "/bus/task", payload).mapCatching {
            json.decodeFromString<BusTaskCreatedResponse>(it)
        }
    }

    private suspend fun request(
        method: String,
        path: String,
        body: String? = null,
    ): Result<String> =
        withContext(Dispatchers.IO) {
            runCatching {
                val conn = (URL("$baseUrl$path").openConnection() as HttpURLConnection)
                try {
                    conn.requestMethod = method
                    conn.connectTimeout = connectTimeoutMs
                    conn.readTimeout = readTimeoutMs
                    conn.setRequestProperty("Accept", "application/json")
                    if (bearerToken.isNotBlank()) {
                        conn.setRequestProperty("Authorization", "Bearer $bearerToken")
                    }
                    if (body != null) {
                        conn.doOutput = true
                        conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                        conn.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
                    }
                    val code = conn.responseCode
                    val stream = if (code in 200..299) conn.inputStream else conn.errorStream
                    val text = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: ""
                    if (code !in 200..299) {
                        val serverErr =
                            runCatching { json.decodeFromString<ErrorBody>(text).error }
                                .getOrDefault("")
                                .ifBlank { text.take(160) }
                        throw IOException("HTTP $code on $method $path: $serverErr")
                    }
                    text
                } finally {
                    conn.disconnect()
                }
            }
        }
}
