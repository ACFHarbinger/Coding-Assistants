package com.rogueplay.remote.network

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class HealthResponse(
    val ok: Boolean = false,
    val service: String = "",
)

@Serializable
data class JobRecord(
    val id: String = "",
    val workflow: String = "",
    val prompt: String = "",
    @SerialName("asset_id") val assetId: String = "",
    val status: String = "",
    val created: String = "",
    val note: String = "",
    @SerialName("has_image") val hasImage: Boolean = false,
    val width: Int? = null,
    val height: Int? = null,
)

@Serializable
data class JobsResponse(
    val jobs: List<JobRecord> = emptyList(),
)

@Serializable
data class TaskRecord(
    val id: String = "",
    val title: String = "",
    val description: String = "",
    val status: String = "pending",
    val by: String = "",
    val where: String = "",
    @SerialName("created_at") val createdAt: String = "",
)

@Serializable
data class TasksResponse(
    val tasks: List<TaskRecord> = emptyList(),
    val unread: Int = 0,
    val pending: Int = 0,
    val open: Int = 0,
)

@Serializable
data class TaskPatchRequest(
    val status: String,
    val note: String = "",
)

@Serializable
data class BoardItem(
    val task: String = "",
    val title: String = "",
    val status: String = "open",
    val assignee: String? = null,
    val from: String = "",
    @SerialName("updated_at") val updatedAt: String = "",
)

@Serializable
data class BoardResponse(
    val board: List<BoardItem> = emptyList(),
    @SerialName("bus_path_name") val busPathName: String = "",
    val posts: Int = 0,
)

@Serializable
data class GpuSlotRecord(
    val slot: Int = 0,
    val state: String = "free",
    val holder: String? = null,
    val since: String? = null,
    val title: String? = null,
    @SerialName("age_minutes") val ageMinutes: Int? = null,
    val stale: Boolean = false,
)

@Serializable
data class ClaimsResponse(
    @SerialName("gpu_slots") val gpuSlots: List<GpuSlotRecord> = emptyList(),
    @SerialName("bus_path_name") val busPathName: String = "",
    val posts: Int = 0,
)

@Serializable
data class QuestionOption(
    val key: String = "",
    val label: String = "",
)

@Serializable
data class QuestionRecord(
    val id: String = "",
    val ts: String = "",
    val from: String = "",
    val task: String? = null,
    val title: String = "",
    val body: String = "",
    val options: List<QuestionOption> = emptyList(),
    val answered: Boolean = false,
)

@Serializable
data class QuestionsResponse(
    val questions: List<QuestionRecord> = emptyList(),
    @SerialName("all_count") val allCount: Int = 0,
    @SerialName("waiting_count") val waitingCount: Int = 0,
)

@Serializable
data class AnswerRequest(
    @SerialName("reply_to") val replyTo: String,
    val option: String? = null,
    val body: String? = null,
)

@Serializable
data class BusTaskRequest(
    val title: String,
    val body: String = "",
    val task: String? = null,
    val to: List<String> = emptyList(),
    val status: String = "open",
)

@Serializable
data class BusTaskCreatedResponse(
    val task: String = "",
)

@Serializable
data class WorkbenchRunSummary(
    val id: String = "",
    val kind: String = "",
    val status: String = "",
)

@Serializable
data class WorkbenchRunsResponse(
    val runs: List<WorkbenchRunSummary> = emptyList(),
)

@Serializable
data class ErrorBody(
    val error: String = "",
)
