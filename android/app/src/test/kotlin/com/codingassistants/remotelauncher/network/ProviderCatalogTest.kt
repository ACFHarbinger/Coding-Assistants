package com.codingassistants.remotelauncher.network

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ProviderCatalogTest {
    @Test
    fun emptyLiveCatalogStillListsEveryKnownProvider() {
        val choices = ProviderCatalog.providerChoices(emptyMap(), "")
        assertEquals(ProviderCatalog.labels.keys.sorted(), choices)
    }

    @Test
    fun emptyLiveCatalogStillHasModelsForAKnownProvider() {
        val models = ProviderCatalog.modelsFor(emptyMap(), "openai")
        assertEquals(ProviderCatalog.fallbackModels["openai"], models)
        assertTrue(models.isNotEmpty())
    }

    @Test
    fun liveModelsWinAndAnEmptyLiveListFallsBack() {
        assertEquals(
            listOf("custom-model"),
            ProviderCatalog.modelsFor(mapOf("openai" to listOf("custom-model")), "openai"),
        )
        assertEquals(
            ProviderCatalog.fallbackModels["claude"],
            ProviderCatalog.modelsFor(mapOf("claude" to emptyList()), "claude"),
        )
    }

    @Test
    fun currentProviderStaysSelectableWhenItIsNotInTheCatalog() {
        val choices = ProviderCatalog.providerChoices(emptyMap(), "local-llama")
        assertTrue(choices.contains("local-llama"))
        assertTrue(choices.contains("openai"))
    }
}
