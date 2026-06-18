#!/usr/bin/env Rscript

# ---------------------------
# Read input CSV
# ---------------------------
df <- read.csv("metrics_average.csv", stringsAsFactors = FALSE)

# Basic validation
required_cols <- c("threshold", "precision", "recall", "f1")
missing <- setdiff(required_cols, names(df))
if (length(missing) > 0) {
  stop(paste0("CSV must contain columns: ", paste(required_cols, collapse = ", "),
              "\nMissing: ", paste(missing, collapse = ", ")))
}

# Ensure numeric
for (col in required_cols) {
  df[[col]] <- suppressWarnings(as.numeric(df[[col]]))
}
if (any(!is.finite(df$threshold)) || any(!is.finite(df$precision)) ||
    any(!is.finite(df$recall))    || any(!is.finite(df$f1))) {
  stop("Non-numeric or missing values found in required columns.")
}

# Sort by threshold
df <- df[order(df$threshold), ]

# ---------------------------
# Output files
# ---------------------------
pdf_out <- "metrics_plot.pdf"
png_out <- "metrics_plot.png"

# ---------------------------
# Plot function
# ---------------------------
plot_metrics <- function(device_fun) {
  device_fun()

  # Slight x padding so lines don't touch y-axis; y without extra padding
  par(
    mar = c(3.5, 4.0, 0.8, 0.8),
    mgp = c(2.2, 0.7, 0),
    xaxs = "r",  # <--- default behavior (adds small margin)
    yaxs = "i"
  )

  # Precompute x range
  x_vals <- df$threshold
  x_range <- range(x_vals)

# 1) Set up plot without drawing lines yet
plot(x_vals, df$precision,
     type = "n",
     xlab = "Distance threshold",
     ylab = "Score",
     ylim = c(0, 1.03),   # <-- extra headroom above 1.0
     xlim = x_range,
     xaxt = "n")

  # 2) Grid behind lines
  grid()

  # 3) Draw axes (x with ticks at thresholds)
  axis(1, at = x_vals)

  # 4) Draw colored metric lines
  #    (change colors here if you want different palette)
  lines(x_vals, df$precision,
        lwd = 2, lty = 1, col = "dodgerblue3")
  lines(x_vals, df$recall,
        lwd = 2, lty = 2, col = "firebrick2")
  lines(x_vals, df$f1,
        lwd = 2, lty = 3, col = "darkgreen")

  # 5) Legend with matching colors and line types
  legend("topright",
         legend = c("Precision", "Recall", "F1"),
         lty = c(1, 2, 3),
         lwd = 2,
         col = c("dodgerblue3", "firebrick2", "darkgreen"),
         bty = "n",
         inset = 0.01)

  dev.off()
}

# ---------------------------
# Generate plots
# ---------------------------
plot_metrics(function() pdf(pdf_out, width = 7, height = 4.2, useDingbats = FALSE))
plot_metrics(function() png(png_out, width = 1200, height = 720, res = 160))

cat("Generated:\n")
cat(" -", pdf_out, "\n")
cat(" -", png_out, "\n")
