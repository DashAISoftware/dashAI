"""Explanatory texts for the RAG preset cards.

Every preset card has an info button that opens a small dialog with two texts:
what the preset does and when it is recommended. The backend owns them, like the
rest of the preset metadata, so the frontend only renders what it receives and
never keeps its own table keyed by preset.
"""

from typing import Dict, Final

from DashAI.back.core.utils import MultilingualString
from DashAI.back.models.RAG.RAG_constants import (
    RAG_PRESET_RECOMMENDED_FOR_KEY,
    RAG_PRESET_WHAT_IT_DOES_KEY,
)

PresetInfo = Dict[str, MultilingualString]


def _info(
    what_it_does: MultilingualString, recommended_for: MultilingualString
) -> PresetInfo:
    """Pair the two texts under their payload keys."""
    return {
        RAG_PRESET_WHAT_IT_DOES_KEY: what_it_does,
        RAG_PRESET_RECOMMENDED_FOR_KEY: recommended_for,
    }


#: Chunking presets, by preset key.
CHUNKING_PRESET_INFO: Final[Dict[str, PresetInfo]] = {
    "small": _info(
        MultilingualString(
            en="Splits the documents into short chunks of a few sentences, so "
            "each retrieved piece is very focused.",
            es="Divide los documentos en fragmentos cortos de pocas oraciones, "
            "de modo que cada pieza recuperada sea muy específica.",
            pt="Divide os documentos em fragmentos curtos de poucas frases, de "
            "modo que cada trecho recuperado seja bem focado.",
            de="Teilt die Dokumente in kurze Chunks von wenigen Sätzen, sodass "
            "jedes gefundene Stück sehr gezielt ist.",
            zh="将文档切分为只有几句话的短片段，使每个检索到的片段都非常聚焦。",
        ),
        MultilingualString(
            en="Recommended for precise questions about specific facts, "
            "definitions or short answers, where a long passage would add noise.",
            es="Se recomienda para preguntas precisas sobre datos puntuales, "
            "definiciones o respuestas breves, donde un pasaje largo agregaría "
            "ruido.",
            pt="Recomendado para perguntas precisas sobre fatos específicos, "
            "definições ou respostas curtas, em que um trecho longo "
            "acrescentaria ruído.",
            de="Empfohlen für präzise Fragen zu einzelnen Fakten, Definitionen "
            "oder kurzen Antworten, bei denen ein langer Abschnitt nur Rauschen "
            "hinzufügen würde.",
            zh="适用于针对具体事实、定义或简短答案的精确提问，此时较长的段落会带来噪声。",
        ),
    ),
    "paragraph": _info(
        MultilingualString(
            en="Splits the documents into paragraph-sized chunks, balancing "
            "precision and context.",
            es="Divide los documentos en fragmentos del largo de un párrafo, "
            "equilibrando precisión y contexto.",
            pt="Divide os documentos em fragmentos do tamanho de um parágrafo, "
            "equilibrando precisão e contexto.",
            de="Teilt die Dokumente in absatzlange Chunks und balanciert dabei "
            "Präzision und Kontext.",
            zh="将文档切分为段落大小的片段，在精确度与上下文之间取得平衡。",
        ),
        MultilingualString(
            en="A good starting point for most documents and questions; "
            "recommended when you are unsure.",
            es="Un buen punto de partida para la mayoría de los documentos y "
            "preguntas; se recomienda si no estás seguro.",
            pt="Um bom ponto de partida para a maioria dos documentos e "
            "perguntas; recomendado quando você não tem certeza.",
            de="Ein guter Ausgangspunkt für die meisten Dokumente und Fragen; "
            "empfohlen, wenn Sie unsicher sind.",
            zh="适合大多数文档和问题的良好起点；不确定时推荐使用。",
        ),
    ),
    "page": _info(
        MultilingualString(
            en="Splits the documents into page-sized chunks that keep a lot of "
            "surrounding context together.",
            es="Divide los documentos en fragmentos del largo de una página, que "
            "mantienen unido mucho contexto circundante.",
            pt="Divide os documentos em fragmentos do tamanho de uma página, que "
            "mantêm muito contexto ao redor reunido.",
            de="Teilt die Dokumente in seitengroße Chunks, die viel "
            "umgebenden Kontext zusammenhalten.",
            zh="将文档切分为页面大小的片段，保留大量相邻上下文。",
        ),
        MultilingualString(
            en="Useful when answers depend on context spread across several "
            "paragraphs, such as explanations or narratives.",
            es="Útil cuando las respuestas dependen de un contexto repartido en "
            "varios párrafos, como explicaciones o narraciones.",
            pt="Útil quando as respostas dependem de contexto distribuído em "
            "vários parágrafos, como explicações ou narrativas.",
            de="Nützlich, wenn Antworten vom Kontext über mehrere Absätze "
            "hinweg abhängen, etwa bei Erklärungen oder Erzählungen.",
            zh="适用于答案依赖多个段落上下文的情况，例如解释说明或叙述性内容。",
        ),
    ),
    "large": _info(
        MultilingualString(
            en="Splits the documents into large sections that keep whole topics "
            "together.",
            es="Divide los documentos en secciones grandes que mantienen temas "
            "completos juntos.",
            pt="Divide os documentos em seções grandes que mantêm tópicos "
            "inteiros juntos.",
            de="Teilt die Dokumente in große Abschnitte, die ganze Themen "
            "zusammenhalten.",
            zh="将文档切分为较大的章节，使整个主题保持在一起。",
        ),
        MultilingualString(
            en="Recommended for questions that need broad context, such as "
            "summaries or comparisons. Each chunk takes more of the model's "
            "context, so fewer of them fit in the prompt.",
            es="Se recomienda para preguntas que necesitan mucho contexto, como "
            "resúmenes o comparaciones. Cada fragmento ocupa más del contexto "
            "del modelo, por lo que caben menos en el prompt.",
            pt="Recomendado para perguntas que precisam de muito contexto, como "
            "resumos ou comparações. Cada fragmento ocupa mais do contexto do "
            "modelo, então cabem menos no prompt.",
            de="Empfohlen für Fragen, die viel Kontext brauchen, etwa "
            "Zusammenfassungen oder Vergleiche. Jeder Chunk belegt mehr vom "
            "Kontext des Modells, daher passen weniger in den Prompt.",
            zh="适用于需要大量上下文的问题，例如摘要或对比。每个片段会占用模型更多的上下文，"
            "因此提示词中能容纳的片段更少。",
        ),
    ),
}

#: Retriever presets, by preset key.
RETRIEVER_PRESET_INFO: Final[Dict[str, PresetInfo]] = {
    "keyword": _info(
        MultilingualString(
            en="Finds the chunks that share the exact words of the question "
            "(BM25). It needs no model download.",
            es="Encuentra los fragmentos que comparten las palabras exactas de la "
            "pregunta (BM25). No requiere descargar ningún modelo.",
            pt="Encontra os fragmentos que compartilham as palavras exatas da "
            "pergunta (BM25). Não exige baixar nenhum modelo.",
            de="Findet die Chunks, die die genauen Wörter der Frage enthalten "
            "(BM25). Es muss kein Modell heruntergeladen werden.",
            zh="查找与问题包含相同词语的片段（BM25），无需下载任何模型。",
        ),
        MultilingualString(
            en="Recommended when questions use the same terms as the documents, "
            "such as names, codes or technical terms, and for a quick start "
            "without downloads.",
            es="Se recomienda cuando las preguntas usan los mismos términos que "
            "los documentos, como nombres, códigos o términos técnicos, y para "
            "partir rápido sin descargas.",
            pt="Recomendado quando as perguntas usam os mesmos termos dos "
            "documentos, como nomes, códigos ou termos técnicos, e para começar "
            "rápido sem downloads.",
            de="Empfohlen, wenn Fragen dieselben Begriffe wie die Dokumente "
            "verwenden, etwa Namen, Codes oder Fachbegriffe, und für einen "
            "schnellen Start ohne Downloads.",
            zh="适用于问题与文档使用相同术语（如名称、代码或专业术语）的情况，"
            "也适合无需下载即可快速开始。",
        ),
    ),
    "semantic": _info(
        MultilingualString(
            en="Finds the chunks whose meaning is closest to the question using "
            "text embeddings, even when the words differ.",
            es="Encuentra los fragmentos cuyo significado es más cercano a la "
            "pregunta usando embeddings de texto, incluso si las palabras "
            "difieren.",
            pt="Encontra os fragmentos cujo significado é mais próximo da "
            "pergunta usando embeddings de texto, mesmo que as palavras "
            "sejam diferentes.",
            de="Findet die Chunks, deren Bedeutung der Frage am nächsten kommt, "
            "mithilfe von Text-Embeddings, auch wenn die Wörter abweichen.",
            zh="使用文本嵌入查找语义上与问题最接近的片段，即使用词不同也能匹配。",
        ),
        MultilingualString(
            en="Recommended when users phrase questions differently from the "
            "documents or in natural language. It requires downloading an "
            "embedding model.",
            es="Se recomienda cuando los usuarios formulan las preguntas de "
            "forma distinta a los documentos o en lenguaje natural. Requiere "
            "descargar un modelo de embeddings.",
            pt="Recomendado quando os usuários formulam as perguntas de forma "
            "diferente dos documentos ou em linguagem natural. Exige baixar um "
            "modelo de embeddings.",
            de="Empfohlen, wenn Nutzer Fragen anders formulieren als in den "
            "Dokumenten oder in natürlicher Sprache. Ein Embedding-Modell muss "
            "heruntergeladen werden.",
            zh="适用于用户提问方式与文档不同或使用自然语言的情况。需要下载嵌入模型。",
        ),
    ),
    "hybrid": _info(
        MultilingualString(
            en="Combines keyword and semantic search and merges both rankings.",
            es="Combina la búsqueda por palabras clave y la semántica, y une "
            "ambos rankings.",
            pt="Combina a busca por palavras-chave e a semântica, e une os dois "
            "rankings.",
            de="Kombiniert die Stichwort- und die semantische Suche und führt "
            "beide Rankings zusammen.",
            zh="结合关键词搜索与语义搜索，并合并两者的排名。",
        ),
        MultilingualString(
            en="Recommended for the best coverage when documents mix exact "
            "terms and varied wording. It is the heaviest option: it needs the "
            "embedding model and runs both searches.",
            es="Se recomienda para lograr la mejor cobertura cuando los "
            "documentos mezclan términos exactos y redacciones variadas. Es la "
            "opción más pesada: necesita el modelo de embeddings y ejecuta "
            "ambas búsquedas.",
            pt="Recomendado para a melhor cobertura quando os documentos "
            "misturam termos exatos e redações variadas. É a opção mais pesada: "
            "exige o modelo de embeddings e executa as duas buscas.",
            de="Empfohlen für die beste Abdeckung, wenn Dokumente exakte "
            "Begriffe und unterschiedliche Formulierungen mischen. Es ist die "
            "aufwendigste Option: Sie benötigt das Embedding-Modell und führt "
            "beide Suchen aus.",
            zh="适用于文档同时包含精确术语和多样表述、需要最佳覆盖率的情况。"
            "这是最耗资源的选项：需要嵌入模型，并同时执行两种搜索。",
        ),
    ),
}
