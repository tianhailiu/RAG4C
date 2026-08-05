.libPaths("~/Rlibs")

library(ggplot2)
library(patchwork)

# ---- 1. Read input CSVs ----
rag4c   <- read.csv("rag4c_obs.csv",   stringsAsFactors = FALSE)
chatgpt <- read.csv("chatgpt_obs.csv", stringsAsFactors = FALSE)
gemini  <- read.csv("gemini_obs.csv",  stringsAsFactors = FALSE)
spacy   <- read.csv("spacy_obs.csv",   stringsAsFactors = FALSE)

rag4c$Method   <- "RAG4C"
chatgpt$Method <- "ChatGPT 5.5"
gemini$Method  <- "Gemini 3.6"
spacy$Method   <- "SpaCy"

all_data <- rbind(rag4c, chatgpt, gemini, spacy)
all_data <- all_data[all_data$Dataset != "Macro-Avg", ]
all_data$DatasetNum <- as.numeric(sub("ds", "", all_data$Dataset))

all_data$Method <- factor(
  all_data$Method,
  levels = c("RAG4C", "ChatGPT 5.5", "Gemini 3.6", "SpaCy")
)

tool_colors <- c(
  "RAG4C"       = "#1f77b4",
  "ChatGPT 5.5" = "#e15759",
  "Gemini 3.6"  = "#8c564b",
  "SpaCy"       = "#bc80bd"
)

tool_linetypes <- c(
  "RAG4C"       = "solid",
  "ChatGPT 5.5" = "dashed",
  "Gemini 3.6"  = "dotdash",
  "SpaCy"       = "dotted"
)

# ---- 2. Metric plot builder ----
build_plot <- function(metric_col, y_label, show_legend = FALSE) {
  Score <- all_data[[metric_col]]

  plot_df <- data.frame(
    DatasetNum = all_data$DatasetNum,
    Score      = Score,
    Method     = all_data$Method
  )

  p <- ggplot(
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
      y = y_label,
      color = "Method",
      linetype = "Method"
    ) +
    theme_minimal(base_size = 11) +
    theme(
      panel.grid.minor = element_blank(),
      legend.position = if (show_legend) "bottom" else "none",
      plot.margin = margin(t = 4, r = 4, b = 4, l = 4)
    )

  p
}

p_prec <- build_plot("Precision", "Precision")
p_rec  <- build_plot("Recall",    "Recall")
p_f1   <- build_plot("F1.score",  "F1-score")

# ---- 3. Legend panel ----
methods <- levels(all_data$Method)

legend_df <- data.frame(
  Method = factor(methods, levels = methods),
  y      = seq_along(methods)
)

p_leg <- ggplot(legend_df) +
  annotate(
    "text", x = 1.9, y = max(legend_df$y) + 1.0,
    label = "Legend", fontface = "bold", size = 4, hjust = 0.5
  ) +
  geom_segment(
    aes(x = 1, xend = 1.7, y = y, yend = y,
        color = Method, linetype = Method),
    linewidth = 0.9
  ) +
  geom_point(
    aes(x = 1.7, y = y, color = Method),
    size = 3
  ) +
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

# ---- 4. Combined figure ----
combined <- (p_prec | p_rec) /
            (p_f1   | p_leg)

ggsave("observable_extraction_all_panels.pdf",
       combined, width = 9, height = 6)

ggsave("observable_extraction_all_panels.png",
       combined, width = 9, height = 6, dpi = 300)

# ---- 5. Preserve the individual metric figures ----
save_metric <- function(metric_col, y_label, file_base) {
  p <- build_plot(metric_col, y_label, show_legend = TRUE)

  ggsave(paste0(file_base, ".png"),
         p, width = 7.5, height = 3.5, dpi = 300)
  ggsave(paste0(file_base, ".pdf"),
         p, width = 7.5, height = 3.5)
}

save_metric("Precision", "Precision", "obs_precision_rag4c_chatgpt_gemini_spacy")
save_metric("Recall",    "Recall",    "obs_recall_rag4c_chatgpt_gemini_spacy")
save_metric("F1.score",  "F1-score",  "obs_f1_rag4c_chatgpt_gemini_spacy")
