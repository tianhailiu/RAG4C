.libPaths("~/Rlibs")   # keep if you use a user library; otherwise remove

library(ggplot2)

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

# Remove macro-average rows
all_data <- all_data[all_data$Dataset != "Macro-Avg", ]

# ds1 -> 1, ds2 -> 2, ...
all_data$DatasetNum <- as.numeric(sub("ds", "", all_data$Dataset))

# Fix method order so colors are consistent across all plots
all_data$Method <- factor(
  all_data$Method,
  levels = c("RAG4C", "ChatGPT 5.5", "Gemini 3.6", "SpaCy", "GraphRAG")
)

# ---- 2. Helper: metric-specific plot WITHOUT legend ----
plot_metric <- function(metric_col, y_label, file_base) {
  Score <- all_data[[metric_col]]

  plot_df <- data.frame(
    DatasetNum = all_data$DatasetNum,
    Score      = Score,
    Method     = all_data$Method
  )

  p <- ggplot(
    plot_df,
    aes(x = DatasetNum, y = Score, color = Method)
  ) +
    geom_line() +
    geom_point(size = 2) +
    scale_x_continuous(breaks = 1:7) +
    scale_y_continuous(limits = c(0, 1), breaks = seq(0, 1, 0.1)) +
    labs(
      x = "Dataset (DS index)",
      y = y_label
    ) +
    theme_minimal(base_size = 11) +
    theme(
      panel.grid.minor = element_blank(),
      legend.position = "none",
      plot.margin = margin(t = 4, r = 4, b = 4, l = 4)
    )

  print(p)

  ggsave(paste0(file_base, ".png"),
         p, width = 7.5, height = 3.5, dpi = 300)
  ggsave(paste0(file_base, ".pdf"),
         p, width = 7.5, height = 3.5)
}

# ---- 3. Helper: legend-only plot ----
plot_legend <- function(file_base) {
  # Any subset with one row per Method is fine; here we take DS7
  legend_df <- all_data[all_data$DatasetNum == max(all_data$DatasetNum), ]

  p_leg <- ggplot(
    legend_df,
    aes(x = 1, y = 1, color = Method)
  ) +
    geom_point(size = 3) +
    scale_x_continuous(limits = c(0, 2)) +
    scale_y_continuous(limits = c(0, 2)) +
    guides(color = guide_legend(title = "Method")) +
    theme_void(base_size = 11) +
    theme(
      legend.position = "center",
      legend.background = element_rect(fill = "white", color = "gray85"),
      plot.margin = margin(t = 4, r = 4, b = 4, l = 4)
    )

  print(p_leg)

  ggsave(paste0(file_base, ".png"),
         p_leg, width = 3.0, height = 3.0, dpi = 300)
  ggsave(paste0(file_base, ".pdf"),
         p_leg, width = 3.0, height = 3.0)
}

# ---- 4. Generate the three metric plots (no legend) ----
plot_metric("Precision", "Precision",
            "syn_precision_no_legend")

plot_metric("Recall",    "Recall",
            "syn_recall_no_legend")

plot_metric("F1.score",  "F1-score",
            "syn_f1_no_legend")

# ---- 5. Generate the legend-only figure ----
plot_legend("syn_legend")
