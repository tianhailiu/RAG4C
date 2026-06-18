.libPaths("~/Rlibs")  # if you use a user library; remove if not needed

library(ggplot2)

# ---- 1. Read input CSVs ----
rag4c   <- read.csv("rag4c_obs.csv",   stringsAsFactors = FALSE)
chatgpt <- read.csv("chatgpt_obs.csv", stringsAsFactors = FALSE)
gemini  <- read.csv("gemini_obs.csv",  stringsAsFactors = FALSE)
spacy   <- read.csv("spacy_obs.csv",   stringsAsFactors = FALSE)

rag4c$Method   <- "RAG4C"
chatgpt$Method <- "ChatGPT"
gemini$Method  <- "Gemini"
spacy$Method   <- "SpaCy"

all_data <- rbind(rag4c, chatgpt, gemini, spacy)

# Remove macro-average from plots
all_data <- all_data[all_data$Dataset != "Macro-Avg", ]

# ds1 -> 1, ds2 -> 2, ...
all_data$DatasetNum <- as.numeric(sub("ds", "", all_data$Dataset))

# ---- Helper to create and save a metric-specific plot ----
plot_metric <- function(metric_col, y_label, file_base) {
  # metric_col is one of "Precision", "Recall", "F1.score"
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
    geom_point() +
    scale_x_continuous(breaks = 1:7) +
    scale_y_continuous(limits = c(0, 1), breaks = seq(0, 1, 0.1)) +
    labs(
      x = "Dataset (DS index)",
      y = y_label,
      color = "Method"
    ) +
    theme_minimal(base_size = 11) +
    theme(
      panel.grid.minor = element_blank(),
      legend.position = c(0.98, 0.02),
      legend.justification = c("left", "top"),
      legend.background = element_rect(fill = "white", color = "gray85"),
      plot.margin = margin(t = 4, r = 4, b = 4, l = 4)
    )

  print(p)

  ggsave(paste0(file_base, ".png"),
         p, width = 7.5, height = 3.5, dpi = 300)
  ggsave(paste0(file_base, ".pdf"),
         p, width = 7.5, height = 3.5)
}

# ---- 3. Generate the three figures ----
plot_metric("Precision", "Precision",  "obs_precision_rag4c_chatgpt_gemini_spacy")
plot_metric("Recall",    "Recall",     "obs_recall_rag4c_chatgpt_gemini_spacy")
plot_metric("F1.score",  "F1-score",   "obs_f1_rag4c_chatgpt_gemini_spacy")
