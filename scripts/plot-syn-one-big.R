.libPaths("~/Rlibs")

library(ggplot2)
library(patchwork)

# ---- 1. Read input CSVs ----
rag4c    <- read.csv("rag4c_syn.csv",    stringsAsFactors = FALSE)
chatgpt  <- read.csv("chatgpt_syn.csv",  stringsAsFactors = FALSE)
gemini   <- read.csv("gemini_syn.csv",   stringsAsFactors = FALSE)
spacy    <- read.csv("spacy_syn.csv",    stringsAsFactors = FALSE)
graphrag <- read.csv("graphrag_syn.csv", stringsAsFactors = FALSE)

rag4c$Method    <- "RAG4C"
chatgpt$Method  <- "ChatGPT 5.5"
gemini$Method   <- "Gemini 3.6"
spacy$Method    <- "SpaCy"
graphrag$Method <- "GraphRAG"

all_data <- rbind(rag4c, chatgpt, gemini, spacy, graphrag)
all_data <- all_data[all_data$Dataset != "Macro-Avg", ]
all_data$DatasetNum <- as.numeric(sub("ds", "", all_data$Dataset))

# FIXED, consistent ordering
all_data$Method <- factor(
  all_data$Method,
  levels = c("RAG4C", "ChatGPT 5.5", "Gemini 3.6", "SpaCy", "GraphRAG")
)

# --- unified colors + line styles ---
tool_colors <- c(
  "RAG4C"       = "#1f77b4",
  "ChatGPT 5.5" = "#e15759",
  "Gemini 3.6"  = "#8c564b",
  "SpaCy"       = "#bc80bd",
  "GraphRAG"    = "#2ca02c"
)

tool_linetypes <- c(
  "RAG4C"       = "solid",
  "ChatGPT 5.5" = "dashed",
  "Gemini 3.6"  = "dotdash",
  "SpaCy"       = "dotted",
  "GraphRAG"    = "twodash"
)

# ---- 2. metric plot builder (NO legend) ----
build_plot <- function(metric_col, y_label) {
  Score <- all_data[[metric_col]]

  plot_df <- data.frame(
    DatasetNum = all_data$DatasetNum,
    Score      = Score,
    Method     = all_data$Method
  )

  ggplot(
    plot_df,
    aes(x = DatasetNum, y = Score,
        color = Method, linetype = Method)
  ) +
    geom_line(linewidth = 0.9) +
    geom_point(size = 2) +
    scale_color_manual(values = tool_colors) +
    scale_linetype_manual(values = tool_linetypes) +
    scale_x_continuous(breaks = 1:7) +
    scale_y_continuous(limits = c(0, 1), breaks = seq(0, 1, 0.2)) +
    labs(
      x = "Dataset",
      y = y_label
    ) +
    theme_minimal(base_size = 11) +
    theme(
      legend.position = "none",
      panel.grid.minor = element_blank(),
      plot.margin = margin(t = 4, r = 4, b = 4, l = 4)
    )
}

p_prec <- build_plot("Precision", "Precision")
p_rec  <- build_plot("Recall",    "Recall")
p_f1   <- build_plot("F1.score",  "F1-score")

# ---- 3. Legend panel (title + white background + line styles) ----
methods <- levels(all_data$Method)

legend_df <- data.frame(
  Method = factor(methods, levels = methods),
  y      = seq_along(methods)
)

p_leg <- ggplot(legend_df) +
  # Title row
  annotate(
    "text", x = 1.9, y = max(legend_df$y) + 1.0,
    label = "Legend", fontface = "bold", size = 4, hjust = 0.5
  ) +

  # short lines
  geom_segment(
    aes(x = 1, xend = 1.7, y = y, yend = y,
        color = Method, linetype = Method),
    linewidth = 0.9
  ) +
  # dots
  geom_point(
    aes(x = 1.7, y = y, color = Method),
    size = 3
  ) +
  # labels
  geom_text(
    aes(x = 1.95, y = y, label = Method),
    hjust = 0, vjust = 0.35, size = 3.5, color = "black"
  ) +

  scale_color_manual(values = tool_colors) +
  scale_linetype_manual(values = tool_linetypes) +

  scale_x_continuous(limits = c(0.7, 3.1)) +
  scale_y_continuous(limits = c(0.5, length(methods) + 1.5)) +

  theme_void(base_size = 11) +
  theme(
    legend.position = "none",
    panel.background = element_rect(fill = "white", color = "white"),
    plot.background  = element_rect(fill = "white", color = "gray80"),
    plot.margin = margin(t = 4, r = 4, b = 4, l = 4)
  )

# ---- 4. Arrange grid ----
combined <- (p_prec | p_rec) /
            (p_f1  | p_leg)

combined

# ---- 5. Save ----
ggsave("synonym_grouping_all_panels.pdf",
       combined, width = 9, height = 6)

ggsave("synonym_grouping_all_panels.png",
       combined, width = 9, height = 6, dpi = 300)
