import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

def chart_city_bar(tickets):
    metros = ['Bengaluru', 'Delhi', 'Hyderabad', 'Mumbai']
    df = tickets[tickets['city'].isin(metros)]
    means = df.groupby('city')['resolution_hours'].mean()
    fig, ax = plt.subplots()
    means.plot(kind='bar', ax=ax)
    ax.set_title('Mean Resolution Time in 4 Cities (Hours)')
    ax.set_ylim(bottom=0)
    ax.legend().remove()
    return fig

def chart_resolution_hist(tickets):
    fig, ax = plt.subplots()
    ax.hist(tickets['resolution_hours'].dropna(), bins=10)
    ax.set_title('Distribution of Resolution Hours')
    return fig

def chart_corr_heatmap(features):
    fig, ax = plt.subplots()
    corr = features.select_dtypes(include=[np.number]).corr()
    im = ax.imshow(corr, cmap='coolwarm')
    ax.set_title('Correlation Matrix')
    return fig