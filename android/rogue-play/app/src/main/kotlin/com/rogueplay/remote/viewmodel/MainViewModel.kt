package com.rogueplay.remote.viewmodel

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.rogueplay.remote.network.BoardItem
import com.rogueplay.remote.network.ControlApi
import com.rogueplay.remote.network.ControlClient
import com.rogueplay.remote.network.GpuSlotRecord
import com.rogueplay.remote.network.JobRecord
import com.rogueplay.remote.network.QuestionRecord
import com.rogueplay.remote.network.TaskRecord
import com.rogueplay.remote.network.WorkbenchRunSummary
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

const val DEFAULT_CONTROL_PORT = 8877

data class AppState(
    val currentScreen: Screen = Screen.Connection,
    val isConnected: Boolean = false,
    val isBusy: Boolean = false,
    val serverHost: String = "",
    val savedToken: String = "",
    val serviceName: String = "",
    val errorMessage: String? = null,
    val statusMessage: String? = null,
    val board: List<BoardItem> = emptyList(),
    val gpuSlots: List<GpuSlotRecord> = emptyList(),
    val questions: List<QuestionRecord> = emptyList(),
    val waitingQuestionsCount: Int = 0,
    val tasks: List<TaskRecord> = emptyList(),
    val openTasksCount: Int = 0,
    val jobs: List<JobRecord> = emptyList(),
    val selectedJob: JobRecord? = null,
    val workbenchRuns: List<WorkbenchRunSummary> = emptyList(),
)

fun parseHostPort(
    input: String,
    defaultPort: Int = DEFAULT_CONTROL_PORT,
): Pair<String, Int> {
    val trimmed =
        input
            .trim()
            .removePrefix("http://")
            .removePrefix("https://")
            .trimEnd('/')
    if (trimmed.isEmpty()) return Pair("", defaultPort)
    val colonIdx = trimmed.lastIndexOf(':')
    if (colonIdx > 0 && colonIdx < trimmed.length - 1) {
        val hostPart = trimmed.substring(0, colonIdx)
        val portPart = trimmed.substring(colonIdx + 1).toIntOrNull()
        if (portPart != null && portPart in 1..65535) {
            return Pair(hostPart, portPart)
        }
    }
    return Pair(trimmed, defaultPort)
}

class MainViewModel(
    application: Application,
) : AndroidViewModel(application) {
    private val tokenStore: TokenStore = EncryptedTokenStore(application)
    private var api: ControlApi? = null

    private val _state =
        MutableStateFlow(
            AppState(
                serverHost = tokenStore.loadHost(),
                savedToken = tokenStore.loadToken(),
            ),
        )
    val state: StateFlow<AppState> = _state.asStateFlow()

    fun connect(
        rawHost: String,
        rawToken: String,
    ) {
        val (host, port) = parseHostPort(rawHost)
        val token = rawToken.trim()
        if (host.isBlank()) {
            _state.update { it.copy(errorMessage = "Enter the PC host or IP address.") }
            return
        }
        val client = ControlClient(host = host, port = port, bearerToken = token)
        viewModelScope.launch {
            _state.update { it.copy(isBusy = true, errorMessage = null, statusMessage = null) }
            client
                .health()
                .onSuccess { health ->
                    api = client
                    tokenStore.saveHost(rawHost.trim())
                    tokenStore.saveToken(token)
                    _state.update {
                        it.copy(
                            isBusy = false,
                            isConnected = health.ok,
                            serverHost = rawHost.trim(),
                            savedToken = token,
                            serviceName = health.service,
                            currentScreen = Screen.Dashboard,
                            errorMessage = null,
                        )
                    }
                    refreshAll()
                }.onFailure { err ->
                    _state.update {
                        it.copy(
                            isBusy = false,
                            isConnected = false,
                            errorMessage = err.message ?: "Failed to connect to control server",
                        )
                    }
                }
        }
    }

    fun refreshAll() {
        val client = api ?: return
        viewModelScope.launch {
            _state.update { it.copy(isBusy = true, errorMessage = null) }
            val jobsRes = client.listJobs()
            val wbRes = client.listWorkbenchRuns()
            val tasksRes = client.listTasks()
            val boardRes = client.getBusBoard()
            val claimsRes = client.getBusClaims()
            val questionsRes = client.getBusQuestions(includeAnswered = false)

            val firstErr =
                listOf(jobsRes, tasksRes, boardRes, questionsRes)
                    .firstOrNull { it.isFailure }
                    ?.exceptionOrNull()
                    ?.message

            _state.update { prev ->
                prev.copy(
                    isBusy = false,
                    jobs = jobsRes.getOrNull()?.jobs ?: prev.jobs,
                    workbenchRuns = wbRes.getOrNull()?.runs ?: prev.workbenchRuns,
                    tasks = tasksRes.getOrNull()?.tasks ?: prev.tasks,
                    openTasksCount = tasksRes.getOrNull()?.open ?: prev.openTasksCount,
                    board = boardRes.getOrNull()?.board ?: prev.board,
                    gpuSlots = claimsRes.getOrNull()?.gpuSlots ?: prev.gpuSlots,
                    questions = questionsRes.getOrNull()?.questions ?: prev.questions,
                    waitingQuestionsCount =
                        questionsRes.getOrNull()?.waitingCount ?: prev.waitingQuestionsCount,
                    errorMessage = firstErr,
                )
            }
        }
    }

    fun inspectJob(jobId: String) {
        val client = api ?: return
        viewModelScope.launch {
            client
                .getJob(jobId)
                .onSuccess { job -> _state.update { it.copy(selectedJob = job, errorMessage = null) } }
                .onFailure { err -> _state.update { it.copy(errorMessage = err.message) } }
        }
    }

    fun answerQuestion(
        questionId: String,
        optionKey: String?,
        note: String,
    ) {
        val client = api ?: return
        viewModelScope.launch {
            _state.update { it.copy(isBusy = true, errorMessage = null, statusMessage = null) }
            client
                .postBusAnswer(replyTo = questionId, option = optionKey, body = note)
                .onSuccess {
                    _state.update { it.copy(statusMessage = "Answer posted for $questionId") }
                    refreshAll()
                }.onFailure { err ->
                    _state.update { it.copy(isBusy = false, errorMessage = err.message) }
                }
        }
    }

    fun updateTaskStatus(
        taskId: String,
        status: String,
        note: String = "",
    ) {
        val client = api ?: return
        viewModelScope.launch {
            _state.update { it.copy(isBusy = true, errorMessage = null, statusMessage = null) }
            client
                .updateTask(taskId = taskId, status = status, note = note)
                .onSuccess {
                    _state.update { it.copy(statusMessage = "Task $taskId -> $status") }
                    refreshAll()
                }.onFailure { err ->
                    _state.update { it.copy(isBusy = false, errorMessage = err.message) }
                }
        }
    }

    fun submitBusTask(
        title: String,
        body: String,
        taskId: String,
        assignee: String,
    ) {
        val client = api ?: return
        val recipients =
            assignee.split(',').map { it.trim() }.filter { it.isNotBlank() }
        viewModelScope.launch {
            _state.update { it.copy(isBusy = true, errorMessage = null, statusMessage = null) }
            client
                .postBusTask(
                    title = title.trim(),
                    body = body.trim(),
                    task = taskId.trim().takeIf { it.isNotBlank() },
                    to = recipients,
                ).onSuccess { created ->
                    _state.update {
                        it.copy(
                            isBusy = false,
                            statusMessage = "Posted task ${created.task} to agent bus",
                            currentScreen = Screen.Dashboard,
                        )
                    }
                    refreshAll()
                }.onFailure { err ->
                    _state.update { it.copy(isBusy = false, errorMessage = err.message) }
                }
        }
    }

    fun navigateTo(screen: Screen) {
        _state.update { it.copy(currentScreen = screen, statusMessage = null) }
    }

    fun disconnect() {
        api = null
        _state.update {
            it.copy(
                isConnected = false,
                currentScreen = Screen.Connection,
                selectedJob = null,
                errorMessage = null,
                statusMessage = null,
            )
        }
    }
}
